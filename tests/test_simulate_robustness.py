"""A auditoria reaproveita a busca e os estimadores de produção."""
import pytest

from scripts.simulate_robustness import run_one, summarize
from src.data import normalize_dataset
from src.genetic import GeneticConfig


def test_run_one_uses_real_search_and_paired_test(sample_raw_data):
    data = normalize_dataset(sample_raw_data)
    config = GeneticConfig(population_size=4, tournament_size=2, generations=2)
    row = run_one(data, 42, config)
    assert row["development"] == 32
    assert row["test"] == 8
    assert row["seed"] == 42
    assert len(row["history"]) == 2
    assert row["n_features"] == sum(row["chromosome"])
    assert row["baseline_fitness"] == pytest.approx(row["baseline_cv_f1"] - .02)
    for model in ("baseline", "genetic"):
        assert sum(map(sum, row[model]["matriz_confusao"])) == 8
        assert sum(row[model]["matriz_confusao"][1]) == row["positives"]
    assert row["genetic_fitness"] >= row["baseline_fitness"] - 1e-6
    summary = summarize([row], 1000)
    assert summary["completed"] == 1
    assert not summary["complete"]
    assert summary["metrics"]["f1"]["paired_delta"]["mean"] == pytest.approx(
        row["genetic"]["f1"] - row["baseline"]["f1"])
    assert summary["reduction"]["mean"] == pytest.approx(1 - row["n_features"]/19)


def test_empty_summary_marks_pending():
    assert summarize([], 1000) == {"completed": 0, "planned": 1000, "complete": False}
