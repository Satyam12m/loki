#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
fixture=$(mktemp -d)
trap 'rm -rf "$fixture"' EXIT
cp "$root/read_readme.py" "$fixture/"
printf '%s\n' '# Sample' '' 'Use FTS5 for search.' 'Another line.' 'Check fTs5 ranking.' > "$fixture/README.md"

check() {
    local label=$1 expected=$2
    shift 2
    if python3 "$fixture/read_readme.py" "$@" > "$fixture/actual" &&
        diff -u "$expected" "$fixture/actual"; then
        echo "PASS $label"
    else
        echo "FAIL $label"
        failed=1
    fi
}

failed=0
nl -ba "$fixture/README.md" > "$fixture/all"
printf '%s\n' "$fixture/README.md:3: Use FTS5 for search." "$fixture/README.md:5: Check fTs5 ranking." > "$fixture/matches"
check 'No keyword prints every numbered line' "$fixture/all"
check 'Keyword keeps original line numbers and ignores case' "$fixture/matches" fts5
check 'Missing keyword produces empty output' /dev/null absent
exit "$failed"
