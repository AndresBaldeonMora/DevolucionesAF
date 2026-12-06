import copy

import pytest
import validar

EXPECTED_GAPS = ["RF-009", "RNF-002"]


@pytest.fixture(scope="module")
def data():
    return validar.load()


@pytest.fixture
def fresh(data):
    return copy.deepcopy(data)


def problems_of(data):
    return validar.check(data)


def test_real_data_has_no_problems(data):
    assert problems_of(data) == []


def test_sizes_match_the_brief(data):
    assert len(data["requirements"]) == 12
    assert len(data["stories"]) == 8
    assert len(data["rules"]) == 10
    assert len(data["tests"]) == 14
    assert {r["id"] for r in data["requirements"] if r["id"].startswith("RNF")} == {
        "RNF-001",
        "RNF-002",
    }


def test_coverage_and_the_two_deliberate_gaps(data):
    covered, total, gaps = validar.coverage(data)
    assert (covered, total) == (10, 12)
    assert gaps == EXPECTED_GAPS


def test_every_test_covers_a_requirement_and_rule_of_that_requirement(data):
    reqs = {r["id"]: r for r in data["requirements"]}
    for test in data["tests"]:
        for code in test["covers"]:
            if code in reqs:
                assert test["id"] in reqs[code]["tests"]


def test_all_text_exists_in_both_languages(data):
    found = list(validar.walk_texts(data["requirements"], "requirements"))
    assert found
    for _, pair in validar.walk_texts(data, "data"):
        assert pair["es"] is not None
        assert pair["en"] is not None


def test_sheet_routes_follow_app_routes(data):
    routes = validar.app_routes()
    assert routes[0] == ""
    assert [s["route"] for s in data["sheets"]] == [*routes, "caso"]


def test_app_only_mentions_existing_codes(data):
    known = {r["id"] for name in ("requirements", "stories", "rules", "tests") for r in data[name]}
    assert set(validar.app_codes()) <= known


def test_process_gateway_carries_the_supervisor_rule(data):
    nodes = {n["id"]: n for n in data["process"]["tobe"]["nodes"]}
    assert nodes["G2"]["rules"] == ["RN-09"]
    flows = [f for f in data["process"]["tobe"]["flows"] if f[0] == "G2"]
    assert {f[1] for f in flows} == {"T04", "T05"}
    assert all(f[3] for f in flows)


def test_decisions_are_chronological_and_sheet_is_not_older(data):
    dates = [d["date"] for d in data["decisions"]["decisions"]]
    assert dates == sorted(dates)
    sheet = next(s for s in data["sheets"] if s["route"] == "decisiones")
    assert sheet["date"] >= dates[-1]


def mutate(fresh, change):
    change(fresh)
    return problems_of(fresh)


def test_detects_unknown_rule(fresh):
    found = mutate(fresh, lambda d: d["requirements"][0]["rules"].append("RN-99"))
    assert any("RN-99" in p for p in found)


def test_detects_unknown_test_and_story(fresh):
    found = mutate(
        fresh,
        lambda d: (
            d["requirements"][1]["tests"].append("CP-999"),
            d["requirements"][2]["stories"].append("HU-999"),
        ),
    )
    assert any("CP-999" in p for p in found)
    assert any("HU-999" in p for p in found)


def test_detects_asymmetric_trace(fresh):
    def change(d):
        d["requirements"][1]["tests"].remove("CP-021")

    found = mutate(fresh, change)
    assert any("CP-021" in p and "no lo lista" in p for p in found)


def test_detects_test_covering_nothing(fresh):
    found = mutate(fresh, lambda d: d["tests"][0].update(covers=[]))
    assert any("no cubre ningún requisito" in p for p in found)


def test_detects_rule_outside_requirement(fresh):
    found = mutate(fresh, lambda d: d["tests"][0]["covers"].append("RN-10"))
    assert any("no pertenece" in p for p in found)


def test_detects_orphan_rule_and_story(fresh):
    def change(d):
        d["rules"].append({"id": "RN-11", "text": {"es": "Regla huérfana", "en": "Orphan rule"}})
        d["stories"].append(
            {
                "id": "HU-099",
                "as": {"es": "a", "en": "a"},
                "want": {"es": "b", "en": "b"},
                "so_that": {"es": "c", "en": "c"},
                "acceptance": [],
            }
        )

    found = mutate(fresh, change)
    assert any("RN-11" in p for p in found)
    assert any("HU-099" in p and "ningún requisito" in p for p in found)
    assert any("HU-099" in p and "criterios" in p for p in found)


def test_detects_missing_translation(fresh):
    def change(d):
        d["rules"][0]["text"]["en"] = ""

    found = mutate(fresh, change)
    assert any("rules[0].text.en" in p for p in found)


def test_detects_untranslated_long_text(fresh):
    def change(d):
        d["rules"][0]["text"]["en"] = d["rules"][0]["text"]["es"]

    found = mutate(fresh, change)
    assert any("sin traducir" in p for p in found)


def test_detects_duplicate_ids_and_bad_format(fresh):
    def change(d):
        d["rules"].append(copy.deepcopy(d["rules"][0]))
        d["tests"][0]["id"] = "CP-1"

    found = mutate(fresh, change)
    assert any("duplicado" in p for p in found)
    assert any("CP-1" in p and "formato" in p for p in found)


def test_detects_broken_process(fresh):
    def change(d):
        d["process"]["tobe"]["flows"].append(["T01", "T99", "", None])
        d["process"]["tobe"]["callouts"].append(
            {"node": "T98", "text": {"es": "Llamada rota", "en": "Broken callout"}}
        )
        d["requirements"][0]["process_step"] = "T98"

    found = mutate(fresh, change)
    assert any("T99" in p for p in found)
    assert any("T98" in p for p in found)


def test_detects_backwards_flow_and_wrong_owner(fresh):
    def change(d):
        d["process"]["tobe"]["flows"].append(["T07", "T02", "", None])
        d["process"]["tobe"]["nodes"][1]["owner"]["es"] = "Almacén"

    found = mutate(fresh, change)
    assert any("hacia atrás" in p for p in found)
    assert any("responsable distinto" in p for p in found)


def test_detects_node_without_flow(fresh):
    def change(d):
        d["process"]["asis"]["nodes"].append(
            {"id": "ZZ", "type": "end", "lane": 0, "x": 500, "label": {"es": "", "en": ""}}
        )

    found = mutate(fresh, change)
    assert any("ZZ" in p and "entrada" in p for p in found)


def test_detects_sheet_problems(fresh):
    def change(d):
        d["sheets"][2]["date"] = "24/11/2026"
        d["sheets"].pop()

    found = mutate(fresh, change)
    assert any("no coincide con las rutas" in p for p in found)
    assert any("fecha no ISO" in p for p in found)


def test_detects_sheet_older_than_decision(fresh):
    def change(d):
        d["decisions"]["decisions"][-1]["date"] = "2027-01-01"

    found = mutate(fresh, change)
    assert any("anterior a su última decisión" in p for p in found)


def test_detects_unknown_enums(fresh):
    def change(d):
        d["requirements"][0]["priority"] = "urgent"
        d["requirements"][0]["status"] = "done"
        d["decisions"]["questions"][0]["status"] = "maybe"

    found = mutate(fresh, change)
    assert any("prioridad" in p for p in found)
    assert any("estado desconocido" in p for p in found)
    assert any("pregunta con estado" in p for p in found)


def test_main_reports_ok(capsys):
    assert validar.main() == 0
    out = capsys.readouterr().out
    assert "Cobertura: 10 de 12" in out
    assert "OK" in out
