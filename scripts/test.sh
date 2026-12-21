#!/bin/sh
# Runs the suite; fails if zero tests ran or any test was skipped.
cd "$(dirname "$0")/.." || exit 1
PY="${PYTHON:-python3}"
out=$("$PY" -m unittest discover -s tests -v 2>&1)
status=$?
echo "$out"
ran=$(echo "$out" | sed -n 's/^Ran \([0-9]*\) test.*/\1/p')
if [ -z "$ran" ] || [ "$ran" -eq 0 ]; then echo "TRIPWIRE: zero tests ran"; exit 1; fi
if echo "$out" | grep -q "skipped"; then echo "TRIPWIRE: a test was skipped"; exit 1; fi
exit $status
