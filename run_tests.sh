#!/usr/bin/env bash
# Run the visible tests and print one PASS/FAIL line per test plus a total.
# Exit status: 0 when every test passed, 1 otherwise (also when pytest cannot start).
# Usage: bash run_tests.sh [extra pytest arguments, e.g. -m m1]
set -u
cd "$(dirname "$0")" || exit 1
PY=${PY:-python3}
REPORT=$(mktemp -t lab03_junit_XXXXXX.xml)
trap 'rm -f "$REPORT"' EXIT

$PY -m pytest -q --tb=no -p no:cacheprovider --junitxml="$REPORT" tests "$@" > /dev/null 2>&1
pytest_status=$?

$PY - "$REPORT" "$pytest_status" <<'EOF'
import sys
import xml.etree.ElementTree as ET

report, pytest_status = sys.argv[1], int(sys.argv[2])
try:
    root = ET.parse(report).getroot()
except (OSError, ET.ParseError):
    print("FAIL pytest could not start (import error or missing files?) -- run: make test")
    print("total: 0 passed, 0 failed  (build-or-zero: this submission scores 0 for code)")
    sys.exit(1)
passed = failed = 0
for case in root.iter("testcase"):
    parts = case.get("classname", "").split(".")          # tests.test_m1_x[.TestClass]
    path = "/".join(parts[:2]) + ".py" if len(parts) >= 2 else parts[0]
    name = "::".join(x for x in (path, "::".join(parts[2:]), case.get("name")) if x)
    if case.find("failure") is not None or case.find("error") is not None:
        failed += 1
        print(f"FAIL {name}")
    elif case.find("skipped") is not None:
        print(f"SKIP {name}")
    else:
        passed += 1
        print(f"PASS {name}")
print(f"total: {passed} passed, {failed} failed")
if failed or pytest_status not in (0, 1) or passed + failed == 0:
    sys.exit(1)
EOF
