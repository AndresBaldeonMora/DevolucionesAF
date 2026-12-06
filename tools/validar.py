import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FILES = ("process", "requirements", "stories", "rules", "tests", "decisions", "sheets")
PATTERNS = {
    "req": re.compile(r"^(RF|RNF)-\d{3}$"),
    "story": re.compile(r"^HU-\d{3}$"),
    "rule": re.compile(r"^RN-\d{2}$"),
    "test": re.compile(r"^CP-\d{3}$"),
}
CODE_IN_TEXT = re.compile(r"\b(?:RF|RNF|HU|RN|CP)-\d{2,3}\b")
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PRIORITIES = {"must", "should", "could"}
STATUSES = {"approved", "review"}


def load(data_dir=DATA):
    out = {}
    for name in FILES:
        with open(Path(data_dir) / f"{name}.json", encoding="utf-8") as handle:
            out[name] = json.load(handle)
    return out


def app_routes(app_path=ROOT / "app.js"):
    text = Path(app_path).read_text(encoding="utf-8")
    found = re.search(r"const ROUTES=\[(.*?)\];", text)
    return [item.strip().strip('"') for item in found.group(1).split(",")]


def app_codes(app_path=ROOT / "app.js"):
    text = Path(app_path).read_text(encoding="utf-8")
    return sorted(set(CODE_IN_TEXT.findall(text)))


def walk_texts(node, path=""):
    if isinstance(node, dict):
        if set(node) == {"es", "en"}:
            yield path, node
            return
        for key, value in node.items():
            yield from walk_texts(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from walk_texts(value, f"{path}[{index}]")


def check_texts(data, problems):
    for name, content in data.items():
        for path, pair in walk_texts(content, name):
            for lang in ("es", "en"):
                value = pair[lang]
                if not isinstance(value, str):
                    problems.append(f"{path}.{lang}: no es texto")
                elif not value.strip() and not path.endswith(".label"):
                    problems.append(f"{path}.{lang}: vacío")
            if (
                isinstance(pair["es"], str)
                and isinstance(pair["en"], str)
                and pair["es"].strip()
                and pair["es"] == pair["en"]
                and len(pair["es"]) > 25
            ):
                problems.append(f"{path}: igual en español e inglés (¿sin traducir?)")


def unique(ids, kind, problems):
    seen = set()
    for item in ids:
        if item in seen:
            problems.append(f"{kind} duplicado: {item}")
        seen.add(item)
    return seen


def check_ids(data, problems):
    kinds = (
        ("requirements", "req"),
        ("stories", "story"),
        ("rules", "rule"),
        ("tests", "test"),
    )
    found = {}
    for name, kind in kinds:
        ids = [item["id"] for item in data[name]]
        found[kind] = unique(ids, kind, problems)
        for item in ids:
            if not PATTERNS[kind].match(item):
                problems.append(f"{item}: formato de código no válido")
    return found


def tobe_nodes(data):
    return {node["id"]: node for node in data["process"]["tobe"]["nodes"]}


def check_references(data, found, problems):
    nodes = tobe_nodes(data)
    tasks = {k for k, v in nodes.items() if v["type"] == "task"}
    for req in data["requirements"]:
        if req["priority"] not in PRIORITIES:
            problems.append(f"{req['id']}: prioridad desconocida {req['priority']}")
        if req["status"] not in STATUSES:
            problems.append(f"{req['id']}: estado desconocido {req['status']}")
        if req["process_step"] not in tasks:
            problems.append(f"{req['id']}: paso {req['process_step']} no es una tarea del TO-BE")
        for key, kind in (("rules", "rule"), ("stories", "story"), ("tests", "test")):
            for ref in req[key]:
                if ref not in found[kind]:
                    problems.append(f"{req['id']}: {key} apunta a {ref}, que no existe")
        if not req["stories"]:
            problems.append(f"{req['id']}: sin historia de usuario")
    for node in nodes.values():
        for ref in node.get("rules", []):
            if ref not in found["rule"]:
                problems.append(f"nodo {node['id']}: regla {ref} no existe")


def check_symmetry(data, found, problems):
    reqs = {r["id"]: r for r in data["requirements"]}
    for test in data["tests"]:
        covered_reqs = [c for c in test["covers"] if PATTERNS["req"].match(c)]
        covered_rules = [c for c in test["covers"] if PATTERNS["rule"].match(c)]
        if not covered_reqs:
            problems.append(f"{test['id']}: no cubre ningún requisito")
        for code in test["covers"]:
            if code not in found["req"] and code not in found["rule"]:
                problems.append(f"{test['id']}: cubre {code}, que no existe")
        for code in covered_reqs:
            req = reqs.get(code)
            if req and test["id"] not in req["tests"]:
                problems.append(f"{test['id']} cubre {code}, pero {code} no lo lista en tests")
            if req:
                for rule in covered_rules:
                    if rule not in req["rules"]:
                        problems.append(f"{test['id']}: la regla {rule} no pertenece a {code}")
        if not test["steps"]:
            problems.append(f"{test['id']}: sin pasos")
    tests = {t["id"]: t for t in data["tests"]}
    for req in data["requirements"]:
        for test_id in req["tests"]:
            test = tests.get(test_id)
            if test and req["id"] not in test["covers"]:
                problems.append(f"{req['id']} lista {test_id}, pero la prueba no lo cubre")


def check_orphans(data, found, problems):
    used_rules = {r for req in data["requirements"] for r in req["rules"]}
    used_rules |= {r for node in tobe_nodes(data).values() for r in node.get("rules", [])}
    for rule in sorted(found["rule"] - used_rules):
        problems.append(f"{rule}: ninguna regla de uso (ni requisito ni nodo) la referencia")
    used_stories = {s for req in data["requirements"] for s in req["stories"]}
    for story in sorted(found["story"] - used_stories):
        problems.append(f"{story}: ningún requisito la referencia")
    for story in data["stories"]:
        if not story["acceptance"]:
            problems.append(f"{story['id']}: sin criterios de aceptación")
        for number, item in enumerate(story["acceptance"], 1):
            if set(item) != {"given", "when", "then"}:
                problems.append(f"{story['id']}: criterio {number} incompleto")


def check_process(data, problems):
    width = 1460
    for key in ("tobe", "asis"):
        process = data["process"][key]
        nodes = {n["id"]: n for n in process["nodes"]}
        unique([n["id"] for n in process["nodes"]], f"nodo {key}", problems)
        incoming = {n: 0 for n in nodes}
        outgoing = {n: 0 for n in nodes}
        for flow in process["flows"]:
            a, b = flow[0], flow[1]
            if a not in nodes or b not in nodes:
                problems.append(f"{key}: flujo {a}->{b} con nodo inexistente")
                continue
            outgoing[a] += 1
            incoming[b] += 1
            if nodes[b]["x"] <= nodes[a]["x"] and abs(nodes[b]["x"] - nodes[a]["x"]) >= 30:
                problems.append(f"{key}: flujo {a}->{b} va hacia atrás")
        for node_id, node in nodes.items():
            if node["lane"] >= len(process["lanes"]):
                problems.append(f"{key}: {node_id} en un carril inexistente")
            if not 0 < node["x"] < width - 30:
                problems.append(f"{key}: {node_id} fuera del lienzo")
            if node["type"] != "start" and incoming[node_id] == 0:
                problems.append(f"{key}: {node_id} sin flujo de entrada")
            if node["type"] != "end" and outgoing[node_id] == 0:
                problems.append(f"{key}: {node_id} sin flujo de salida")
            if node["type"] in ("task", "gateway"):
                for field in ("desc", "owner", "io"):
                    if field not in node:
                        problems.append(f"{key}: {node_id} sin {field}")
                lane = (
                    process["lanes"][node["lane"]]["es"]
                    if node["lane"] < len(process["lanes"])
                    else ""
                )
                if "owner" in node and node["owner"]["es"] != lane:
                    problems.append(f"{key}: {node_id} tiene responsable distinto de su carril")
        for callout in process["callouts"]:
            if callout["node"] not in nodes:
                problems.append(f"{key}: llamada a {callout['node']}, que no existe")


def check_meta(data, problems):
    routes = app_routes()
    sheet_routes = [s["route"] for s in data["sheets"]]
    expected = [*routes, "caso"]
    if sheet_routes != expected:
        problems.append(
            f"sheets.json no coincide con las rutas de app.js: {sheet_routes} != {expected}"
        )
    codes = [s["code"] for s in data["sheets"]]
    unique(codes, "lámina", problems)
    for number, code in enumerate(codes):
        if code != f"DV-{number:02d}":
            problems.append(f"lámina {code}: se esperaba DV-{number:02d}")
    for sheet in data["sheets"]:
        if not ISO.match(sheet["date"]):
            problems.append(f"lámina {sheet['code']}: fecha no ISO")
        if not re.match(r"^[A-Z]$", sheet["rev"]):
            problems.append(f"lámina {sheet['code']}: revisión no válida")
    decisions = data["decisions"]["decisions"]
    dates = [d["date"] for d in decisions]
    if dates != sorted(dates):
        problems.append("decisiones fuera de orden cronológico")
    for date in dates:
        if not ISO.match(date):
            problems.append(f"decisión con fecha no ISO: {date}")
    sheet = next((s for s in data["sheets"] if s["route"] == "decisiones"), None)
    if sheet and dates and sheet["date"] < max(dates):
        problems.append("la lámina de decisiones es anterior a su última decisión")
    for question in data["decisions"]["questions"]:
        if question["status"] not in ("open", "answered"):
            problems.append(f"pregunta con estado desconocido: {question['status']}")


def check_app_codes(data, found, problems):
    known = found["req"] | found["story"] | found["rule"] | found["test"]
    for code in app_codes():
        if code not in known:
            problems.append(f"app.js menciona {code}, que no existe en los datos")


def coverage(data):
    reqs = data["requirements"]
    gaps = [r["id"] for r in reqs if not r["tests"]]
    return len(reqs) - len(gaps), len(reqs), gaps


def check(data):
    problems = []
    check_texts(data, problems)
    found = check_ids(data, problems)
    check_references(data, found, problems)
    check_symmetry(data, found, problems)
    check_orphans(data, found, problems)
    check_process(data, problems)
    check_meta(data, problems)
    check_app_codes(data, found, problems)
    return problems


def main():
    data = load()
    problems = check(data)
    covered, total, gaps = coverage(data)
    for problem in problems:
        print("PROBLEMA:", problem)
    print(f"Cobertura: {covered} de {total} requisitos con al menos un caso de prueba")
    if gaps:
        print("Sin caso de prueba (deliberado y visible en el sitio):", ", ".join(gaps))
    print("OK" if not problems else f"{len(problems)} problemas")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
