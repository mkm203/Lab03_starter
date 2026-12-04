"""Check the import boundaries between the services of this project, by reading their code (ast).

Usage:  python3 check_boundaries.py [project folder]      (default: the current folder)
A service is a top-level package whose name ends in _service. Rules, for every module of
every service X (its tests included):
  1. it imports nothing local except X itself: not another service, not mboachop_mono,
     not nkappay_fake, not tests, not the project's scripts;
  2. a relative import never climbs out of X;
  3. only X/adapters.py may import an HTTP client library: the adapter is the only door out.
Exit status: 0 no violation; 1 violations (one line each: file:line: problem).
Provided with Lab 3: do not modify it (the lecturer marks with an untouched copy).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

HTTP_LIBRARIES = {"requests", "httpx", "httpx2", "urllib3", "aiohttp", "urllib.request", "http.client"}


def local_names(root: Path) -> set[str]:
    """Top-level names a module of this project could import: packages and .py scripts."""
    packages = {p.parent.name for p in root.glob("*/__init__.py")}
    return packages | {p.stem for p in root.glob("*.py")}


def service_packages(root: Path) -> list[str]:
    return sorted(p.parent.name for p in root.glob("*_service/__init__.py"))


def imported_names(node: ast.AST, module_parts: list[str]) -> list[str]:
    """Absolute dotted names imported by an Import/ImportFrom node ('' for an escaping import)."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if node.level == 0:
        return [node.module or ""]
    package = module_parts[:-1]                      # the package that contains the module
    if node.level > len(package):
        return [""]
    base = package[:len(package) - node.level + 1]
    return [".".join(base + ([node.module] if node.module else []))]


def http_library(node: ast.AST, name: str) -> str | None:
    """The HTTP library an import brings in (also `from urllib import request`), or None."""
    if name in HTTP_LIBRARIES or name.split(".")[0] in HTTP_LIBRARIES:
        return name
    if isinstance(node, ast.ImportFrom):
        return next((f"{name}.{a.name}" for a in node.names if f"{name}.{a.name}" in HTTP_LIBRARIES), None)
    return None


def find_violations(root) -> list[str]:
    root = Path(root)
    local = local_names(root)
    problems = []
    for service in service_packages(root):
        for path in sorted((root / service).rglob("*.py")):
            rel = path.relative_to(root)
            parts = list(rel.with_suffix("").parts)
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(rel))
            except SyntaxError as exc:
                problems.append(f"{rel.as_posix()}:{exc.lineno}: does not parse ({exc.msg})")
                continue
            for node in ast.walk(tree):
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                for name in imported_names(node, parts):
                    top = name.split(".")[0]
                    where = f"{rel.as_posix()}:{node.lineno}"
                    if name == "":
                        problems.append(f"{where}: a relative import climbs out of {service}")
                    elif top in local and top != service:
                        kind = "another service" if top.endswith("_service") else "not part of the service"
                        problems.append(f"{where}: imports {name} ({kind})")
                    elif parts[-1] != "adapters" and (http := http_library(node, name)):
                        problems.append(f"{where}: imports {http} outside {service}/adapters.py")
    return problems


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else Path(".")
    services = service_packages(root)
    problems = find_violations(root) if services else ["no service package (*_service/__init__.py) found"]
    for problem in problems:
        print(problem)
    modules = sum(len(list((root / s).rglob("*.py"))) for s in services)
    print(f"boundaries: {len(services)} services, {modules} modules, "
          + (f"{len(problems)} violation{'s' if len(problems) != 1 else ''}" if problems else "no violation"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
