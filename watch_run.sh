#!/bin/bash
# Live monitor for a running NMC evaluation - thin wrapper around scripts/tools/watch_run.py (as in DoE and MoSJE).
#
#   ./watch_run.sh              one snapshot
#   ./watch_run.sh 30           refresh every 30s until the run completes
#   ./watch_run.sh 30 <run_dir> <pipeline_log>
#
# Read-only; safe to run in a second terminal while the evaluation is going.
cd "$(dirname "$0")" || exit 1
ARGS=()
[ -n "$1" ] && ARGS+=(--loop "$1")
[ -n "$2" ] && ARGS+=(--run "$2")
[ -n "$3" ] && ARGS+=(--log "$3")
exec .venv/bin/python scripts/tools/watch_run.py "${ARGS[@]}"
