"""Regressões da tentativa parcial e da separação do último sucesso."""
from pathlib import Path

from src.ui_data import model_input


def test_snapshot_normalizes_equivalent_fields_and_missing_total(client_app):
    app, _ = client_app
    app._apply_profile("Exemplo 1")
    form = app._form_data()
    form["total_missing"] = True
    first = model_input(form)
    form["SeniorCitizen"] = int(form["SeniorCitizen"])
    form["tenure"] = float(form["tenure"])
    form["TotalCharges"] = 999999
    assert model_input(form) == first
    assert first["TotalCharges"] is None
    assert isinstance(first["SeniorCitizen"], str)
    assert isinstance(first["tenure"], int)


def test_failed_attempt_preserves_previous_snapshot_and_releases_lock(client_app, monkeypatch):
    app, ui = client_app
    monkeypatch.setattr(app, "DATASET", Path(__file__))
    app.main()
    snapshot = {"customer": app._current_customer()}
    ui.session_state["workflow_run"] = snapshot

    def fail_read(path):
        raise OSError("detalhe interno privado")

    monkeypatch.setattr(app, "load_dataset", fail_read)
    app._request_prediction()
    ui.reset_render()
    app.main()
    attempt = ui.session_state["workflow_attempt"]
    assert attempt["phase"] == "failed"
    assert attempt["elapsed_seconds"] is None
    assert attempt["chromosome"] is None
    assert attempt["events"][0] == "[EXECUÇÃO] Processamento iniciado."
    assert "detalhe interno privado" not in "\n".join(attempt["events"])
    assert "detalhe interno privado" not in ui.session_state["prediction_error"]
    assert ui.session_state["workflow_run"] is snapshot
    assert ui.session_state["prediction_running"] is False
    assert app._prediction_button_label() == "Tentar novamente"
    ui.reset_render()
    app.main()
    assert ui.button_options("Tentar novamente")["disabled"] is False
    assert ui.session_state["workflow_attempt"] is attempt


def test_failed_search_keeps_observed_candidate_and_generation(client_app, monkeypatch):
    app, ui = client_app
    monkeypatch.setattr(app, "DATASET", Path(__file__))
    monkeypatch.setattr(app, "load_dataset", lambda path: [1, 2, 3])
    monkeypatch.setattr(app, "split_dataset", lambda *args, **kwargs: ([1, 2], [3], [0, 1], [1]))
    monkeypatch.setattr(app, "evaluate_cv", lambda *args, **kwargs: {"f1": {"media": 0.5}})
    chromosome = (1,) + (0,) * 18

    def fail_search(*args, on_evaluation, on_generation, **kwargs):
        event = {"geracao": 1, "individuo": 1, "populacao": 24,
                 "cromossomo": chromosome, "caracteristicas": ("gender",),
                 "dobras": 3, "etapa": "inicio", "avaliados": 0}
        on_evaluation(event)
        on_evaluation({**event, "etapa": "fim", "avaliados": 1,
                       "f1_cv": 0.5, "aptidao": 0.49})
        on_generation({"geracao": 1, "melhor_f1_cv": 0.5,
                       "melhor_aptidao": 0.49, "caracteristicas": 1})
        raise RuntimeError("falha controlada")

    monkeypatch.setattr(app, "select_features", fail_search)
    app.main()
    app._request_prediction()
    ui.reset_render()
    app.main()
    attempt = ui.session_state["workflow_attempt"]
    assert attempt["phase"] == "failed"
    assert attempt["chromosome"] == chromosome
    assert attempt["evaluated_subsets"] == 1
    assert len(attempt["history"]) == 1
    assert attempt["elapsed_seconds"] >= 0
    assert attempt["search_started_at"] is None
    assert ui.session_state["workflow_run"] is None
    assert ui.session_state["prediction_running"] is False



def test_chromosome_rendering_uses_state_and_separate_history_note(client_app):
    app, ui = client_app
    chromosome = (1,) + (0,) * 18
    for status, candidate, historical, expected in (
        ("idle", None, False, "Cromossomos"),
        ("running", None, False, "Cromossomos"),
        ("running", chromosome, False, "Cromossomos em avaliação"),
        ("complete", chromosome, False, "Cromossomo selecionado"),
        ("stale", chromosome, True, "Cromossomo selecionado"),
        ("invalid", chromosome, True, "Cromossomo selecionado"),
        ("invalid", None, False, "Cromossomo indisponível"),
        ("error", chromosome, False, "Último cromossomo avaliado"),
        ("error", None, False, "Cromossomo indisponível"),
    ):
        slot = ui.empty()
        app._render_chromosome(candidate, status, slot=slot, historical=historical)
        markup, = slot.markup
        assert f"<h3>{expected}</h3>" in markup
        assert ('class="n3-history-note"' in markup) is historical
        assert markup.count('class="churn-bit ') == 19
        assert markup.count('class="churn-bit is-unavailable"') == (19 if candidate is None else 0)



def test_history_chart_preserves_measured_coordinates_on_standard_and_expanded_axes(client_app):
    import re
    from xml.etree import ElementTree

    import pytest

    app, ui = client_app
    cases = (
        ([(1, .62, .56), (3, .6059, .596442)], (.56, .59, .62)),
        ([(1, .63, .55), (15, .64, .54)], (.54, .59, .64)),
    )
    for series, (low, middle, high) in cases:
        history = [{"geracao": g, "melhor_f1_cv": f1, "melhor_aptidao": fitness}
                   for g, f1, fitness in series]
        slot = ui.empty()
        app._history_chart(history, slot=slot)
        markup, = slot.markup
        labels = re.findall(r'<span style="top:(\d+)%">([^<]+)</span>', markup)
        assert labels == [(str(i * 50), f"{value:.2f}".replace(".", ","))
                          for i, value in enumerate((high, middle, low))]
        svg = ElementTree.fromstring(re.search(r'<svg class="churn-chart-svg".*?</svg>', markup).group())
        grid = svg.find("g")
        assert [line.get("y1") for line in grid if line.get("class") is None] == ["0", "120", "240"]
        assert len(grid.findall("line")) == 7
        curves = svg.findall("polyline")
        markers = svg.findall("g")[1:]
        assert len(curves) == 2
        assert len(markers) == len(series)
        for index, curve in enumerate(curves, start=1):
            points = [tuple(map(float, point.split(","))) for point in curve.get("points").split()]
            assert len(points) == len(series)
            for i, ((x, y), row) in enumerate(zip(points, series)):
                assert x == pytest.approx(5 + 987 * (row[0] - 1) / 14, abs=.006)
                assert y == pytest.approx(240 * (high - row[index]) / (high - low), abs=.006)
                assert 0 <= y <= 240
                circle = markers[i].findall("circle")[1 if index == 1 else 0]
                assert (float(circle.get("cx")), float(circle.get("cy"))) == (x, y)



def test_metrics_history_preserves_canonical_heading_support_and_values(client_app):
    app, ui = client_app
    model = dict(f1=.60, precision=.65, recall=.55, accuracy=.80, roc_auc=.84,
                 matriz_confusao=[[926, 109], [165, 209]])
    run = {"summary": {"baseline": model, "genetico": model,
                       "baseline_cv_f1": .5952, "genetic_cv_f1": .6059,
                       "baseline_count": 19, "genetic_count": 9,
                       "reduction_pct": 52.6, "test_count": 1409}}
    initial, complete, historical = ui.empty(), ui.empty(), ui.empty()
    app._render_technical(None, slot=initial)
    app._render_technical(run, slot=complete)
    app._render_technical(run, slot=historical, historical=True)
    for slot in (initial, complete, historical):
        assert '<h3 class="n3-metrics-sr-only">Avaliação dos modelos</h3>' in slot.markup[0]
    note = '<span class="n3-history-note">Execução anterior</span>'
    assert note not in initial.markup[0]
    assert note not in complete.markup[0]
    assert historical.markup[0].count(note) == 1
    assert historical.markup[0].replace(note, "") == complete.markup[0]


def test_information_tooltips_are_static_and_do_not_repeat_dynamic_results(client_app):
    import re
    from html import unescape

    app, ui = client_app
    expected = {
      "Modelo de referência": "Regressão logística treinada com todas as 19 características disponíveis.\n\nServe como referência para avaliar o desempenho do modelo com seleção genética.\n\nProbabilidades a partir de 50% indicam previsão de cancelamento.",
      "Modelo com seleção genética": "Regressão logística treinada com as características selecionadas pelo algoritmo genético.\n\nBusca equilibrar desempenho preditivo e redução da quantidade de características utilizadas.\n\nProbabilidades a partir de 50% indicam previsão de cancelamento.",
      "Cromossomos": "Cada cromossomo representa uma combinação de características candidatas ao treinamento do modelo.\n\nCada um dos 19 genes indica inclusão (1) ou exclusão (0). Travessões indicam que ainda não há candidato disponível.\n\nDurante a busca, são exibidos os candidatos em avaliação. Ao final, permanece aquele com o maior fitness encontrado.",
      "Diferenças entre modelos": "Compara o desempenho dos dois modelos no mesmo conjunto de teste, subtraindo os resultados da referência dos resultados da seleção genética.\n\nF1-score: equilíbrio entre precisão e recall.\nRecall: proporção dos cancelamentos corretamente identificados.\nFalsos negativos: cancelamentos que o modelo deixou de identificar.\n\nValores maiores de F1-score e recall e menores de falsos negativos são desejáveis."
    }
    def get_tips(markup):
        return {unescape(title): unescape(body) for title, body in re.findall(
            r'data-n3-tip="info" data-n3-tip-title="([^"]*)" data-n3-tip-body="([^"]*)"', markup)}

    idle, complete = ui.empty(), ui.empty()
    app._render_prediction_comparison(None, "idle", slot=idle)
    run = {"predictions": {"baseline": {"probabilidade_cancelamento": .82, "classe": 1},
                           "genetico": {"probabilidade_cancelamento": .76, "classe": 1}},
           "summary": {"genetic_count": 9}}
    app._render_prediction_comparison(run, "complete", slot=complete)
    assert get_tips(idle.markup[0]) == get_tips(complete.markup[0])
    chrom, impact = ui.empty(), ui.empty()
    app._render_chromosome(None, "idle", slot=chrom)
    app._render_impact(None, slot=impact)
    actual = get_tips(idle.markup[0] + chrom.markup[0] + impact.markup[0])
    assert actual == expected
    assert all(len(body.split("\n\n")) == 3 for body in actual.values())
    for slot in (idle, complete, chrom, impact):
        buttons = re.findall(r'<button type="button" class="n3-info-trigger".*?</button>',
                             slot.markup[0], flags=re.S)
        assert len(buttons) in (1, 2)
        assert all("\n" not in button and "\r" not in button for button in buttons)
        assert all("&#10;&#10;" in button for button in buttons)


def test_tooltip_attribute_encoding_survives_html_round_trip(client_app):
    from html.parser import HTMLParser

    app, _ = client_app
    title = 'Título "A" & B'
    body = "Primeiro <parágrafo>\n\nSegundo & terceiro\r\nÚltimo"
    markup = '<button ' + app._tooltip_attributes(title, body, kind="info") + '></button>'
    assert "\n" not in markup and "\r" not in markup

    class Parser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            self.attrs = dict(attrs)

    parser = Parser()
    parser.feed(markup)
    assert parser.attrs["data-n3-tip-title"] == title
    assert parser.attrs["data-n3-tip-body"] == body



def test_analytic_tooltip_payload_uses_snapshot_and_measured_generation(client_app):
    import json
    from html.parser import HTMLParser

    app, ui = client_app

    class Parser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.targets = []
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if attrs.get("data-n3-tip") == "analytic":
                self.targets.append(attrs)

    def parse(slot):
        parser = Parser()
        parser.feed(slot.markup[0])
        return parser.targets

    app._apply_profile("Exemplo 1")
    snapshot = app._current_customer()
    chromosome = (0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 1, 1, 1, 0, 1)
    slot = ui.empty()
    app._render_chromosome(chromosome, "stale", slot=slot, customer=snapshot, historical=True)
    genes = parse(slot)
    assert len(genes) == 19
    expected = ["Feminino", "Não", "Não", "Não", "3 meses", "Sim", "Sim",
                "Fibra óptica", "Não", "Não", "Não", "Não", "Sim", "Sim",
                "Mensal", "Sim", "Cheque eletrônico", "95,50", "286,50"]
    for gene, value, bit in zip(genes, expected, chromosome):
        fields = [["Valor do cliente", value],
                  ["Participação no modelo", "Incluída (1)" if bit else "Excluída (0)"]]
        assert json.loads(gene["data-n3-tip-fields"]) == fields
        assert gene["data-n3-tip-body"] == " · ".join(f"{k}: {v}" for k, v in fields)
    empty = ui.empty()
    app._render_chromosome(None, "idle", slot=empty)
    assert not parse(empty)
    missing = ui.empty()
    app._render_chromosome(chromosome, "error", slot=missing,
                           customer={**snapshot, "TotalCharges": None})
    assert json.loads(parse(missing)[-1]["data-n3-tip-fields"])[0] == ["Valor do cliente", "Indisponível"]
    chart = ui.empty()
    app._history_chart([{"geracao": 3, "melhor_f1_cv": .6059, "melhor_aptidao": .596442}], slot=chart)
    points = parse(chart)
    assert len(points) == 1
    assert points[0]["data-n3-tip-title"] == "Geração 3"
    assert json.loads(points[0]["data-n3-tip-fields"]) == [["F1-score (CV)", "0,6059"], ["Fitness", "0,596442"]]


def test_running_status_icon_preserves_scan_frame_and_static_alternatives():
    from src.carbon_icons import status_icon

    scan = status_icon("activity")
    assert 'viewBox="0 0 42 42"' in scan
    assert 'class="n3-scan-line"' in scan
    assert 'x="9" y="20" width="24" height="2"' in scan
    for name in ("play", "checkmark", "renew", "warning--alt", "close"):
        icon = status_icon(name)
        assert 'viewBox="0 0 42 42"' in icon
        assert 'class="n3-scan-line"' not in icon
