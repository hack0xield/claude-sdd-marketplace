#!/usr/bin/env bash
# The project's checks, by the sdd check contract (conventions 9.2): one `ok <stage>` or
# `FAIL <stage>` line per stage, plus `WARN …` lines; exit non-zero on the first failure.
# ./check.sh runs the fast tier; ./check.sh --full adds the full-tier stages.
# Check-only: it must change no tracked file. Written by sdd-init; edit the stages freely, but
# keep the stage names the project's adapter looks for (its docstring says which).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

tier=fast
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --full ) ]]; then
    echo "usage: ./check.sh [--full]" >&2
    exit 2
fi
if [[ ${1:-} == --full ]]; then
    tier=full
fi

script_start=$SECONDS

# Runs one stage's bash command; prints its output and stops the script when it fails.
check() {
    local name=$1 command=$2 start=$SECONDS rc=0 output
    output=$(bash -c "$command" 2>&1) || rc=$?
    if ((rc != 0)); then
        echo "$output"
        echo "FAIL $name"
        exit 1
    fi
    echo "ok   $name $((SECONDS - start)) s"
}

{{FAST}}

if [[ $tier == full ]]; then
{{FULL}}
fi

echo "check.sh $tier: $((SECONDS - script_start)) s"
