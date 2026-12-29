#!/usr/bin/env bash
# run_gate.sh results.json BASE_SHA HEAD_SHA. BLOCKED if either the head policy or the base branch's own policy blocks.
set -u
results=$1 base=$2 head=$3
new=audit/FOX-MASTER-QUALITY-001/R5.1/FINDINGS_REGISTER.json
old=audit/FOX-MASTER-QUALITY-001/CLOSURE/FINDINGS_REGISTER.json
tmp=$(mktemp -d)
args=()
if git show "$base:$new" > "$tmp/base.json" 2>/dev/null || git show "$base:$old" > "$tmp/base.json" 2>/dev/null; then
  args=(--base-register "$tmp/base.json")
fi
rc=0
echo "== rules of this change"
python3 quality/policy.py --register "$new" "${args[@]}" --results "$results" --expect-sha "$head" || rc=1
echo "== rules of the base branch"
if git show "$base:quality/policy.py" > "$tmp/policy.py" 2>/dev/null && [ ${#args[@]} -gt 0 ]; then
  if grep -q -- '--base-register' "$tmp/policy.py"; then
    python3 "$tmp/policy.py" --register "$tmp/base.json" "${args[@]}" --results "$results" --expect-sha "$head" || rc=1
  else
    python3 "$tmp/policy.py" "$results" "$tmp/base.json" || rc=1   # R5 command line
  fi
else
  echo "RELEASE GATE: BLOCKED (the base branch has no gate to confirm against)"; rc=1
fi
exit $rc
