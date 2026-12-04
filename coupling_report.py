"""Measure the coupling of the monolith: which module touches which table, and who needs whom.

Usage:  python3 coupling_report.py [package folder]          (default: mboachop_mono)
Reads the "-- area:" line above each table of the package's schema.sql, then the SQL text and
the imports of every module (with ast). db.py is left out: it creates and seeds every table.
Prints the table-access matrix (R read, W write; lower case = a table of another area), the
calls between modules, the foreign keys that cross areas, and per area the afferent coupling
Ca, the efferent coupling Ce, the instability I = Ce / (Ca + Ce) ("-" when undefined) and the
dependency cycles.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

AREA = re.compile(r"--\s*area:\s*(\w+)\s*\n\s*CREATE TABLE\s+(\w+)", re.I)
TABLE_BODY = re.compile(r"CREATE TABLE\s+(\w+)\s*\((.*?)\n\);", re.I | re.S)
FOREIGN_KEY = re.compile(r"(\w+)\s+TEXT[^,]*REFERENCES\s+(\w+)", re.I)
WRITE = re.compile(r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+(\w+)", re.I)
READ = re.compile(r"\b(?:FROM|JOIN)\s+(\w+)", re.I)


def module_facts(path: Path, modules: set[str]) -> tuple[set[str], set[str], set[str]]:
    """(tables read, tables written, 'module.name' used from sibling modules) of one module."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    sql = " ".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    written = set(WRITE.findall(sql))
    read = set(READ.findall(re.sub(r"\bDELETE\s+FROM\b", "", sql, flags=re.I)))
    imported = {a.asname or a.name: a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                and n.level == 1 and n.module is None for a in n.names if a.name in modules}
    calls = {f"{imported[n.value.id]}.{n.attr}" for n in ast.walk(tree)
             if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in imported}
    calls |= {f"{n.module}.{a.name}" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
              and n.level == 1 and n.module in modules for a in n.names}
    return read, written, calls


def report(package: Path) -> str:
    schema = (package / "schema.sql").read_text(encoding="utf-8")
    area_of = {table: area for area, table in AREA.findall(schema)}
    tables = list(area_of)
    paths = sorted(p for p in package.glob("*.py") if p.stem not in ("__init__", "__main__", "db"))
    modules = {p.stem for p in paths}
    facts = {p.stem: module_facts(p, modules) for p in paths}
    width = {t: len(t) + 2 for t in tables}
    lines = [f"coupling of {package.name}: {len(tables)} tables, {len(set(area_of.values()))} areas, "
             f"{len(paths)} modules", "(db.py is left out: it creates and seeds every table)", "",
             "table access (R read, W write; lower case = a table of another area)",
             ("  " + f"{'module':<15}" + "".join(f"{t:<{width[t]}}" for t in tables)).rstrip()]
    depends: dict[str, set[str]] = {m: set() for m in modules}
    for module, (read, written, calls) in facts.items():
        cells = []
        for t in tables:
            mark = ("R" if t in read else "") + ("W" if t in written else "")
            if mark and area_of[t] != module:
                mark = mark.lower()
                depends[module].add(area_of[t])
            cells.append(f"{mark or '.':<{width[t]}}")
        depends[module] |= {c.split(".")[0] for c in calls}
        lines.append(("  " + f"{module + '.py':<15}" + "".join(cells)).rstrip())
    lines += ["", "calls between modules"]
    lines += [f"  {m}.py -> {c}" for m, (_, _, calls) in facts.items() for c in sorted(calls)] or ["  none"]
    lines += ["", "foreign keys that cross areas"]
    for table, body in TABLE_BODY.findall(schema):
        for column, target in FOREIGN_KEY.findall(body):
            if area_of.get(target) != area_of.get(table):
                lines.append(f"  {table}.{column} -> {target}  ({area_of[table]} -> {area_of[target]})")
    lines += ["", "dependencies between areas", f"  {'area':<12}{'depends on':<40}{'Ca':>3}{'Ce':>4}  I"]
    for area in sorted(depends):
        ca = sum(area in deps for deps in depends.values())
        ce = len(depends[area])
        instability: float | None = ce / (ca + ce) if ca + ce else None      # undefined: "-"
        shown = "-" if instability is None else f"{instability:.2f}"
        lines.append(f"  {area:<12}{', '.join(sorted(depends[area])) or '-':<40}{ca:>3}{ce:>4}  {shown}")
    cycles = sorted({tuple(sorted((a, b))) for a in depends for b in depends[a] if a in depends.get(b, set())})
    lines.append("  cycles: " + (", ".join(f"{a} <-> {b}" for a, b in cycles) if cycles else "none"))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(report(Path(sys.argv[1] if len(sys.argv) > 1 else "mboachop_mono")), end="")
