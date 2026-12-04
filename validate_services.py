"""Validate the MboaChop service catalogue (services.yaml) and its context map (CONTEXT_MAP.md).

Usage:  python3 validate_services.py [services.yaml] [--context-map FILE] [--monolith FILE]
                                    [--catalogue-only]
        (defaults: services.yaml, then CONTEXT_MAP.md and mboachop_mono/schema.sql next to it;
        --catalogue-only skips the context map while you write the catalogue)
Exit status: 0 both documents are valid; 1 at least one rule is broken (one line per
problem on stdout); 2 usage or input error (file missing or unreadable, not YAML) on stderr.
Provided with Lab 3: do not modify it (the lecturer marks with an untouched copy).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

KEYS = ("name", "owner", "style", "owns-tables", "provides-endpoints", "depends-on")
STYLES = ("rest", "graphql", "external")
NAME = re.compile(r"^[a-z][a-z0-9-]*$")
TABLE = re.compile(r"^[a-z][a-z0-9_]*$")
ENDPOINT = re.compile(r"^(GET|POST|PUT|PATCH|DELETE) /\S*$")
UP_ROLES, DOWN_ROLES = ("S", "OHS", "PL", "SK", "P"), ("C", "CF", "ACL", "SK", "P")
SECTIONS = ("Bounded contexts", "Relationships", "Ubiquitous language")
REL_COLUMNS = ("Upstream", "Downstream", "Upstream role", "Downstream role", "Through")
TERM_COLUMNS = ("Term", "Context", "Meaning")


class InputError(Exception):
    """A file that cannot be read or parsed: exit status 2."""


def load_yaml(path: Path):
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    try:
        return yaml.safe_load(text)
    except RecursionError as exc:
        raise InputError(f"{path} is nested too deeply to be a service catalogue") from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        raise InputError(f"{path} is not valid YAML{where}: {getattr(exc, 'problem', None) or exc}") from exc


def monolith_tables(schema: Path) -> list[str]:
    try:
        text = schema.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read {schema}: {exc}") from exc
    return re.findall(r"CREATE TABLE\s+(\w+)", text, re.I)


# ----------------------------------------------------------------------------- services.yaml
def kind(value) -> str:
    """The YAML name of a value's type, for messages."""
    names = {type(None): "null", bool: "boolean", int: "integer", float: "number", str: "string",
             list: "list", dict: "mapping"}
    return names.get(type(value), type(value).__name__)


def check_schema(doc) -> list[str]:
    """Shape and types of every entry; the other checks run only when this list is empty."""
    if not isinstance(doc, dict) or "services" not in doc:
        return ['top level: a mapping with the key "services" is required']
    services = doc["services"]
    if not isinstance(services, list):
        return [f"services: a list is required, got {kind(services)}"]
    if not services:
        return ["services: the catalogue declares no service"]
    problems = []
    for n, svc in enumerate(services):
        if not isinstance(svc, dict):
            problems.append(f"services[{n}]: a mapping is required, got {kind(svc)}")
            continue
        label = f"services[{n}]" + (f" ({svc['name']})" if isinstance(svc.get("name"), str) else "")
        problems += [f'{label}: missing key "{k}"' for k in KEYS if k not in svc]
        problems += [f'{label}: unknown key "{k}"' for k in svc if k not in KEYS]
        if "name" in svc and not (isinstance(svc["name"], str) and NAME.match(svc["name"])):
            problems.append(f"{label}: name must be a lower-case word such as orders")
        if "owner" in svc and not (isinstance(svc["owner"], str) and svc["owner"].strip()):
            problems.append(f"{label}: owner must be a non-empty string")
        if "style" in svc and svc["style"] not in STYLES:
            problems.append(f"{label}: style must be one of {', '.join(STYLES)}")
        for key, pattern, what, nonempty in (("owns-tables", TABLE, "table names", False),
                                             ("provides-endpoints", ENDPOINT, '"METHOD /path" strings', True),
                                             ("depends-on", NAME, "service names", False)):
            value = svc.get(key)
            if key in svc and not (isinstance(value, list) and (value or not nonempty)
                                   and all(isinstance(v, str) and pattern.match(v) for v in value)):
                problems.append(f"{label}: {key} must be a {'non-empty ' if nonempty else ''}list of {what}")
            elif key in svc and len(set(value)) != len(value):
                problems.append(f"{label}: {key} lists the same entry twice")
    return problems


def find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    """A dependency cycle as [a, b, ..., a] starting at its smallest name, or None."""
    state: dict[str, int] = {}                       # 1 = on the current path, 2 = done
    path: list[str] = []

    def visit(node: str) -> list[str] | None:
        state[node] = 1
        path.append(node)
        for nxt in sorted(graph.get(node, [])):
            if state.get(nxt) == 1:
                cycle = path[path.index(nxt):]
                start = cycle.index(min(cycle))
                return cycle[start:] + cycle[:start] + [min(cycle)]
            if nxt in graph and state.get(nxt) is None and (found := visit(nxt)):
                return found
        state[node] = 2
        path.pop()
        return None

    for node in sorted(graph):
        if state.get(node) is None and (found := visit(node)):
            return found
    return None


def check_catalogue(doc, monolith: list[str] = ()) -> list[str]:
    """Every rule of the manual's section 3.1; returns the problems (empty list = valid)."""
    problems = check_schema(doc)
    if problems:
        return problems
    services = doc["services"]
    names = [s["name"] for s in services]
    problems += [f"service {n} is declared {names.count(n)} times" for n in sorted(set(names)) if names.count(n) > 1]
    owners: dict[str, list[str]] = {}
    providers: dict[str, list[str]] = {}
    for s in services:
        for table in s["owns-tables"]:
            owners.setdefault(table, []).append(s["name"])
        for endpoint in s["provides-endpoints"]:
            providers.setdefault(endpoint, []).append(s["name"])
    problems += [f"table {t} is owned by {len(o)} services: {', '.join(sorted(o))}"
                 for t, o in sorted(owners.items()) if len(o) > 1]
    problems += [f"table {t} of the monolith is owned by no service" for t in monolith if t not in owners]
    problems += [f"endpoint {e} is provided by {len(p)} services: {', '.join(sorted(p))}"
                 for e, p in sorted(providers.items()) if len(p) > 1]
    for s in services:
        problems += [f"{s['name']} depends on unknown service {d}" for d in s["depends-on"] if d not in names]
    cycle = find_cycle({s["name"]: [d for d in s["depends-on"] if d in names] for s in services})
    if cycle:
        problems.append("dependency cycle: " + " -> ".join(cycle))
    return problems


def metrics(services: list[dict]) -> dict[str, tuple[int, int, float | None]]:
    """(Ca, Ce, I) per service: afferent and efferent coupling, instability Ce / (Ca + Ce);
    I is None (undefined, printed "-") for a service with Ca + Ce = 0."""
    result = {}
    for s in services:
        ce = len(s["depends-on"])
        ca = sum(s["name"] in other["depends-on"] for other in services)
        result[s["name"]] = (ca, ce, ce / (ca + ce) if ca + ce else None)
    return result


def start_order(services: list[dict]) -> list[str]:
    """Services in an order where everything a service depends on starts before it."""
    pending = {s["name"]: set(s["depends-on"]) for s in services}
    order: list[str] = []
    while pending:
        ready = sorted(n for n, deps in pending.items() if deps <= set(order))
        order.append(ready[0])
        del pending[ready[0]]
    return order


# ----------------------------------------------------------------------------- CONTEXT_MAP.md
def sections(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            found[current] = []
        elif current is not None:
            found[current].append(line)
    return found


def table_rows(lines: list[str]) -> tuple[list[str], list[dict[str, str]]]:
    rows = [[c.strip().strip("`").strip() for c in line.strip().strip("|").split("|")]
            for line in lines if line.strip().startswith("|")]
    rows = [r for r in rows if not all(set(c) <= set("-: ") for c in r)]      # drop |---|---|
    if not rows:
        return [], []
    header = rows[0]
    return header, [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rows[1:]]


def bullet_lines(lines: list[str]) -> list[str]:
    """The bullets of a section, each joined with its indented continuation lines."""
    bullets: list[str] = []
    for ln in lines:
        if ln.lstrip().startswith(("- ", "* ")):
            bullets.append(ln.strip())
        elif bullets and ln.startswith((" ", "\t")) and ln.strip():
            bullets[-1] += " " + ln.strip()
    return bullets


def roles(cell: str) -> list[str]:
    return [r for r in re.split(r"[,\s]+", cell) if r]


def check_context_map(text: str, services: list[dict]) -> list[str]:
    """Structure of the context map and its agreement with services.yaml (manual section 3.2)."""
    problems = []
    todo = next((n for n, line in enumerate(text.splitlines(), 1) if "TODO" in line), None)
    if todo:
        problems.append(f"still contains TODO (line {todo})")
    found = sections(text)
    problems += [f'missing section "## {s}"' for s in SECTIONS if s not in found]
    by_name = {s["name"]: s for s in services}
    if "Bounded contexts" in found:
        bullets = bullet_lines(found["Bounded contexts"])
        for svc in by_name:
            mine = [b for b in bullets if f"`{svc}`" in b]
            if not mine:
                problems.append(f"no bullet under Bounded contexts names the service `{svc}`")
            elif not re.search(r"\b(core|supporting|generic)\b", mine[0], re.I):
                problems.append(f"the bullet of `{svc}` must say core, supporting or generic subdomain")
    if "Relationships" in found:
        header, rows = table_rows(found["Relationships"])
        if not set(REL_COLUMNS) <= set(header):
            problems.append(f"the Relationships table needs the columns {', '.join(REL_COLUMNS)}")
        else:
            problems += check_relationships(rows, by_name)
    if "Ubiquitous language" in found:
        header, rows = table_rows(found["Ubiquitous language"])
        if not set(TERM_COLUMNS) <= set(header):
            problems.append(f"the Ubiquitous language table needs the columns {', '.join(TERM_COLUMNS)}")
        else:
            if len(rows) < 4:
                problems.append("the Ubiquitous language table needs at least 4 terms")
            problems += [f'term "{r["Term"]}": unknown context "{r["Context"]}"'
                         for r in rows if r["Context"] not in by_name]
            contexts: dict[str, set[str]] = {}
            for r in rows:
                contexts.setdefault(r["Term"].lower(), set()).add(r["Context"])
            if rows and max(len(c) for c in contexts.values()) < 2:
                problems.append("no term is defined in two contexts")
    return problems


def check_relationships(rows: list[dict[str, str]], by_name: dict[str, dict]) -> list[str]:
    problems, seen = [], set()
    for r in rows:
        up, down = r["Upstream"], r["Downstream"]
        where = f"relationship U {up} / D {down}"
        ups, downs = roles(r["Upstream role"]), roles(r["Downstream role"])
        problems += [f'{where}: unknown upstream role "{x}" (use {", ".join(UP_ROLES)})' for x in ups if x not in UP_ROLES]
        problems += [f'{where}: unknown downstream role "{x}" (use {", ".join(DOWN_ROLES)})' for x in downs if x not in DOWN_ROLES]
        if not ups or not downs:
            problems.append(f"{where}: both ends need a role")
        if ("S" in ups) != ("C" in downs):
            problems.append(f"{where}: customer/supplier needs S upstream and C downstream")
        problems += [f"{where}: {x} must appear at both ends" for x in ("SK", "P") if (x in ups) != (x in downs)]
        if not r["Through"]:
            problems.append(f"{where}: the Through column is empty")
        if up in by_name and by_name[up]["style"] == "external" and ("C" in downs or not {"ACL", "CF"} & set(downs)):
            problems.append(f"{where}: {up} is external, so {down} must be ACL or CF, never C")
        if up in by_name and down in by_name:
            seen.add((down, up))
            if up not in by_name[down]["depends-on"]:
                problems.append(f"{where}: services.yaml has no {down} depends-on {up}")
    for svc in by_name.values():
        problems += [f"services.yaml says {svc['name']} depends on {d}, but no row has "
                     f"Upstream {d} and Downstream {svc['name']}"
                     for d in svc["depends-on"] if d in by_name and (svc["name"], d) not in seen]
    return problems


def core_conformist_warnings(text: str, services: list[dict]) -> list[str]:
    """Unit 3, Principle 4.1: a core context never conforms to a model it cannot influence.
    A core service downstream of an external one without ACL gets a warning, never a problem."""
    found = sections(text)
    bullets = bullet_lines(found.get("Bounded contexts", []))
    kind = {}
    for svc in services:
        mine = next((b for b in bullets if f"`{svc['name']}`" in b), "")
        match = re.search(r"\b(core|supporting|generic)\b", mine, re.I)
        kind[svc["name"]] = match.group(1).lower() if match else ""
    by_name = {s["name"]: s for s in services}
    _, rows = table_rows(found.get("Relationships", []))
    return [f"warning: {r.get('Downstream')} (core) conforms to the external {r.get('Upstream')}; "
            "the course expects an anticorruption layer (Unit 3, Principle 4.1)"
            for r in rows if by_name.get(r.get("Upstream"), {}).get("style") == "external"
            and kind.get(r.get("Downstream")) == "core"
            and "ACL" not in roles(r.get("Downstream role") or "")]


# ----------------------------------------------------------------------------- command line
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="validate_services.py", description="Validate services.yaml and CONTEXT_MAP.md.")
    parser.add_argument("services", nargs="?", default="services.yaml")
    parser.add_argument("--context-map", dest="context_map")
    parser.add_argument("--monolith")
    parser.add_argument("--catalogue-only", action="store_true", help="do not check the context map")
    args = parser.parse_args(argv)
    path = Path(args.services)
    cmap = Path(args.context_map) if args.context_map else path.parent / "CONTEXT_MAP.md"
    schema = Path(args.monolith) if args.monolith else path.parent / "mboachop_mono" / "schema.sql"
    try:
        doc = load_yaml(path)
        if args.monolith and not schema.is_file():
            raise InputError(f"cannot read {schema}")
        tables = monolith_tables(schema) if schema.is_file() else []
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    problems = check_catalogue(doc, tables)
    if problems:
        print(f"{path.name}: {len(problems)} problem{'s' if len(problems) > 1 else ''}")
        print("\n".join(f"  - {p}" for p in problems))
    else:
        services = doc["services"]
        tables_n = sum(len(s["owns-tables"]) for s in services)
        print(f"{path.name}: valid -- {len(services)} services, {tables_n} tables, "
              f"{sum(len(s['provides-endpoints']) for s in services)} endpoints, "
              f"{sum(len(s['depends-on']) for s in services)} dependencies")
        print("  service       style      Ca  Ce  I")
        for svc_name, (ca, ce, inst) in sorted(metrics(services).items()):
            style = next(s["style"] for s in services if s["name"] == svc_name)
            print(f"  {svc_name:<13} {style:<9} {ca:>3} {ce:>3}  {'-' if inst is None else f'{inst:.2f}'}")
        print(f"  start order: {', '.join(start_order(services))}")
    if args.catalogue_only:
        return 1 if problems else 0
    if check_schema(doc):
        print(f"{cmap.name}: not checked (fix {path.name} first)")
        return 1
    if not cmap.is_file():
        print(f"{cmap.name}: file not found")
        return 1
    try:
        map_text = cmap.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read {cmap}: {exc}", file=sys.stderr)
        return 2
    map_problems = check_context_map(map_text, doc["services"])
    if map_problems:
        print(f"{cmap.name}: {len(map_problems)} problem{'s' if len(map_problems) > 1 else ''}")
        print("\n".join(f"  - {p}" for p in map_problems))
    else:
        for warning in core_conformist_warnings(map_text, doc["services"]):
            print(f"  ! {warning}")
        known = {s["name"] for s in doc["services"]}
        rel = sum(d in known for s in doc["services"] for d in s["depends-on"])
        print(f"{cmap.name}: valid -- {len(doc['services'])} contexts described, "
              f"{rel} relationships match depends-on")
    return 1 if problems or map_problems else 0


if __name__ == "__main__":
    sys.exit(main())
