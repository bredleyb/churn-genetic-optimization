"""Auditoria de robustez: buscas completas, pareadas por divisão estratificada.

Não altera o algoritmo, a interface ou os artefatos de compare_models.
Os resultados são salvos por semente e a execução pode ser retomada.
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

from src.data import FEATURE_COLUMNS, load_dataset, split_dataset
from src.evaluation import evaluate_test
from src.genetic import GeneticConfig, select_features
from src.model import build_classifier

METRICS = ("f1", "precision", "recall", "accuracy", "roc_auc")
DATA = Path("data/raw/WA_Fn-UseC_-Telco-Customer-Churn.csv")
OUTPUT = Path("results/simulacoes_robustez")
_WORKER_DATA = None
_WORKER_OUTPUT = None


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_value(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def make_manifest(data_path, runs, start_seed):
    config = asdict(GeneticConfig())
    config.pop("random_state")
    if git_value("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Há alterações versionadas locais. Use uma revisão limpa.")
    return {
        "schema": 1,
        "git_head": git_value("rev-parse", "HEAD"),
        "dataset_sha256": file_sha(data_path),
        "runs": runs,
        "start_seed": start_seed,
        "test_size": .2,
        "config": config,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "sklearn": sklearn.__version__,
    }


def run_one(data, seed, config=GeneticConfig()):
    """Uma execução integral. Teste reservado nunca é recebido pela busca."""
    start = perf_counter()
    config = replace(config, random_state=seed)
    with threadpool_limits(limits=1):
        x_dev, x_test, y_dev, y_test = split_dataset(data, random_state=seed)
        reference_cv = None

        def record(event):
            nonlocal reference_cv
            if event["etapa"] == "fim" and all(event["cromossomo"]):
                reference_cv = float(event["f1_cv"])

        search = select_features(x_dev, y_dev, config, on_evaluation=record)
        assert reference_cv is not None  # Cromossomo completo na população inicial.
        baseline = build_classifier().fit(x_dev, y_dev)
        genetic = build_classifier(search.selected_features).fit(x_dev, y_dev)
        base_test = evaluate_test(baseline, x_test, y_test)
        genetic_test = evaluate_test(genetic, x_test, y_test)
    prevalence = float(y_test.mean())
    return {
        "seed": seed,
        "development": len(x_dev),
        "test": len(x_test),
        "positives": int(y_test.sum()),
        "baseline": base_test,
        "genetic": genetic_test,
        "always_positive_f1": 2 * prevalence / (1 + prevalence),
        "selected_features": list(search.selected_features),
        "chromosome": list(search.chromosome),
        "n_features": len(search.selected_features),
        "baseline_cv_f1": reference_cv,
        "baseline_fitness": reference_cv - config.penalty,
        "genetic_cv_f1": search.best_cv_f1,
        "genetic_fitness": search.best_fitness,
        "first_generation_fitness": search.history[0]["melhor_aptidao"],
        "history": search.history,
        "evaluated_subsets": search.evaluated_subsets,
        "search_seconds": search.elapsed_seconds,
        "total_seconds": perf_counter() - start,
    }


def init_worker(data_path, output):
    global _WORKER_DATA, _WORKER_OUTPUT
    _WORKER_DATA = load_dataset(data_path)
    _WORKER_OUTPUT = output


def worker(seed):
    result = run_one(_WORKER_DATA, seed)
    write_json(_WORKER_OUTPUT / "seeds" / f"{seed}.json", result)
    return seed, result["genetic"]["f1"] - result["baseline"]["f1"], result["n_features"]


def read_results(output, seeds):
    allowed = set(seeds)
    rows = []
    for path in sorted((output / "seeds").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        if row["seed"] not in allowed or path.stem != str(row["seed"]):
            raise ValueError(f"Resultado fora do protocolo: {path}")
        rows.append(row)
    return sorted(rows, key=lambda row: row["seed"])


def distribution(values):
    a = np.asarray(values, dtype=float)
    return {
        "mean": float(a.mean()), "median": float(np.median(a)),
        "std": float(a.std()), "min": float(a.min()), "max": float(a.max()),
        "p05": float(np.quantile(a, .05)), "p95": float(np.quantile(a, .95)),
    }


def summarize(rows, planned):
    n = len(rows)
    summary = {"completed": n, "planned": planned, "complete": n == planned}
    if not n:
        return summary
    delta = np.array([r["genetic"]["f1"] - r["baseline"]["f1"] for r in rows])
    reduction = np.array([1 - r["n_features"] / len(FEATURE_COLUMNS) for r in rows])
    fn = np.array([r["genetic"]["matriz_confusao"][1][0] -
                   r["baseline"]["matriz_confusao"][1][0] for r in rows])
    summary["metrics"] = {
        metric: {
            "baseline": distribution([r["baseline"][metric] for r in rows]),
            "genetic": distribution([r["genetic"][metric] for r in rows]),
            "paired_delta": distribution([r["genetic"][metric] -
                                          r["baseline"][metric] for r in rows]),
        } for metric in METRICS
    }
    summary["selected_count"] = distribution([r["n_features"] for r in rows])
    summary["reduction"] = distribution(reduction)
    summary["false_negatives_delta"] = distribution(fn)
    summary["false_positives_delta"] = distribution([
        r["genetic"]["matriz_confusao"][0][1] - r["baseline"]["matriz_confusao"][0][1]
        for r in rows])
    summary["genetic_beats_trivial_positive_rate"] = float(np.mean([
        r["genetic"]["f1"] > r["always_positive_f1"] for r in rows]))
    summary["f1_win_rate"] = float(np.mean(delta > 1e-12))
    summary["f1_tie_rate"] = float(np.mean(np.abs(delta) <= 1e-12))
    summary["f1_loss_rate"] = float(np.mean(delta < -1e-12))
    summary["no_extra_false_negatives_rate"] = float(np.mean(fn <= 0))
    summary["sensitivity"] = [
        {"tolerance": tol, "f1_within_rate": float(np.mean(delta >= -tol - 1e-12)),
         "joint_reduction_25pct_rate": float(np.mean((delta >= -tol - 1e-12) &
                                                       (reduction >= .25)))}
        for tol in (0., .01, .02, .05)
    ]
    summary["fitness_gain_over_baseline"] = distribution([
        r["genetic_fitness"] - r["baseline_fitness"] for r in rows])
    summary["fitness_gain_after_first_generation"] = distribution([
        r["genetic_fitness"] - r["first_generation_fitness"] for r in rows])
    summary["cv_test_gap_genetic"] = distribution([
        r["genetic_cv_f1"] - r["genetic"]["f1"] for r in rows])
    summary["cv_test_gap_baseline"] = distribution([
        r["baseline_cv_f1"] - r["baseline"]["f1"] for r in rows])
    summary["feature_frequency"] = {
        feature: sum(feature in r["selected_features"] for r in rows) / n
        for feature in FEATURE_COLUMNS
    }
    summary["evaluated_subsets"] = distribution([r["evaluated_subsets"] for r in rows])
    summary["search_seconds"] = distribution([r["search_seconds"] for r in rows])
    return summary


def make_markdown(s):
    lines = ["# Auditoria de robustez", "",
             f"Execuções completas: {s['completed']}/{s['planned']}.",
             "Divisões 80/20 estratificadas, com busca integral e comparação pareada.",
             "Resultados parciais não autorizam concluir a auditoria.", ""]
    if not s["completed"]:
        return "\n".join(lines)
    lines += ["| Métrica | Média referência | Média genética | Δ médio | P05–P95 do Δ |",
              "|---|---:|---:|---:|---:|"]
    for name, d in s["metrics"].items():
        delta = d["paired_delta"]
        lines.append(f"| {name} | {d['baseline']['mean']:.4f} | {d['genetic']['mean']:.4f} | "
                     f"{delta['mean']:+.4f} | {delta['p05']:+.4f} a {delta['p95']:+.4f} |")
    lines += ["", f"Características médias: {s['selected_count']['mean']:.2f}/19.",
              f"Redução média: {s['reduction']['mean']:.2%}.",
              f"Vitórias/empates/derrotas em F1: {s['f1_win_rate']:.2%} / "
              f"{s['f1_tie_rate']:.2%} / {s['f1_loss_rate']:.2%}.",
              f"Falsos negativos adicionais (média): {s['false_negatives_delta']['mean']:+.2f}.",
              f"Sem aumento de FN: {s['no_extra_false_negatives_rate']:.2%}.",
              "", "## Sensibilidade ao custo de simplificação",
              "| Perda máxima de F1 | Frequência dentro da tolerância | Também reduz ≥25% |",
              "|---|---:|---:|"]
    for row in s["sensitivity"]:
        lines.append(f"| {row['tolerance']:.0%} (absoluta) | {row['f1_within_rate']:.2%} | "
                     f"{row['joint_reduction_25pct_rate']:.2%} |")
    lines += ["", "## Seleção de características", "| Característica | Frequência |",
              "|---|---:|"]
    for feature, rate in sorted(s["feature_frequency"].items(), key=lambda p: -p[1]):
        lines.append(f"| {feature} | {rate:.2%} |")
    lines += ["", "## Limitações",
              "As divisões reutilizam registros do mesmo dataset. Os percentis são "
              "descritivos e não constituem intervalos de confiança independentes.",
              "As tolerâncias são critérios exploratórios, não custos de negócio validados.",
              "O estudo compara com todas as características; não demonstra superioridade "
              "da busca genética sobre outras estratégias de seleção.", ""]
    return "\n".join(lines)


def export_results(output, seeds):
    rows = read_results(output, seeds)
    s = summarize(rows, len(seeds))
    write_json(output / "resumo.json", s)
    (output / "relatorio.md").write_text(make_markdown(s), encoding="utf-8")
    columns = ["seed", "n_features", "evaluated_subsets", "search_seconds", "total_seconds",
               "baseline_cv_f1", "genetic_cv_f1", "baseline_fitness", "genetic_fitness",
               "first_generation_fitness", "selected_features"]
    columns += [f"{model}_{metric}" for model in ("baseline", "genetic")
                for metric in (*METRICS, "fn", "fp")]
    with (output / "simulacoes.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for r in rows:
            row = {key: r[key] for key in columns[:11]}
            row["selected_features"] = ";".join(r["selected_features"])
            for model in ("baseline", "genetic"):
                row.update({f"{model}_{metric}": r[model][metric] for metric in METRICS})
                row[f"{model}_fn"] = r[model]["matriz_confusao"][1][0]
                row[f"{model}_fp"] = r[model]["matriz_confusao"][0][1]
            writer.writerow(row)
    destination = output.parent / "simulacoes-para-revisao.zip"
    temporary = destination.with_suffix(".tmp")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as z:
        for name in ("manifesto.json", "resumo.json", "relatorio.md", "simulacoes.csv"):
            z.write(output / name, name)
        for row in rows:
            name = f"seeds/{row['seed']}.json"
            z.write(output / name, name)
    os.replace(temporary, destination)
    print(f"\n{len(rows)}/{len(seeds)} concluídas. ZIP: {destination}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--runs", type=int, default=1000)
    parser.add_argument("--start-seed", type=int, default=42)
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--limit", type=int, help="Executa até N sementes novas, sem alterar o protocolo.")
    args = parser.parse_args()
    if args.runs < 1 or args.start_seed < 0 or args.start_seed + args.runs > 2**32 or args.workers < 1:
        parser.error("Intervalo de sementes ou número de workers inválido.")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit deve ser positivo.")
    manifest = make_manifest(args.data, args.runs, args.start_seed)
    data = load_dataset(args.data)
    if len(data) != 7043 or int(data["Churn"].sum()) != 1869:
        raise ValueError("O dataset não corresponde às contagens do Telco Customer Churn original.")
    manifest["records"] = len(data)
    manifest["positives"] = int(data["Churn"].sum())
    manifest_file = args.output / "manifesto.json"
    if manifest_file.exists():
        if json.loads(manifest_file.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Protocolo, dataset, revisão ou versões mudaram. Use outro --output.")
    else:
        if any((args.output / "seeds").glob("*.json")):
            raise ValueError("Resultados sem manifesto. Use outro --output.")
        write_json(manifest_file, manifest)
    seeds = list(range(args.start_seed, args.start_seed + args.runs))
    done = {row["seed"] for row in read_results(args.output, seeds)}
    pending = [seed for seed in seeds if seed not in done][:args.limit]
    count = len(done)
    print(f"Protocolo: {args.runs} buscas integrais; {count} já concluídas; "
          f"{len(pending)} novas; {args.workers} processos.", flush=True)
    try:
        if pending:
            with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker,
                                     initargs=(args.data, args.output)) as executor:
                # Lotes pequenos limitam o trabalho restante em caso de interrupção.
                for i in range(0, len(pending), args.workers):
                    batch = [executor.submit(worker, seed) for seed in pending[i:i+args.workers]]
                    for future in as_completed(batch):
                        seed, delta, features = future.result()
                        count += 1
                        print(f"[{count}/{args.runs}] seed={seed} | "
                              f"delta F1={delta:+.4f} | {features}/19 atributos", flush=True)
    finally:
        export_results(args.output, seeds)


if __name__ == "__main__":
    main()
