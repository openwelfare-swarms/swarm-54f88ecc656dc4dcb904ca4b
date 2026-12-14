#!/bin/sh
# Usage: timeout 30s sh preflight/check.sh /path/to/public/codex-skills
# Run in a clean Swarm work checkout, as an ordinary user without credentials.
# This checks wording, preserved instructions and transport only. No model or grader runs.
set -eu
root=$(pwd)
scratch=$(mktemp -d)
trap 'python3 -I -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$scratch"' EXIT
git clone --quiet --shared --no-checkout "$1" "$scratch/source"
cd "$scratch/source"
git checkout --quiet --detach 50d4c5a10918fbb7a6ca94fb0d58b4391f4a42ff
git apply --index "$root/candidate.patch"
test "$(git write-tree)" = 9cd342d141957bc94e85d4457466d0c690d13c74
for side in original candidate; do
    if test "$side" = candidate; then
        git apply --index "$root/preflight.patch"
        test "$(git write-tree)" = 9065d909db26e45d2ae57be3633b1d0f2e686521
    fi
    echo "$side"
    python3 -IB "$root/preflight/preflight.py" kept > "$scratch/$side"
    python3 -IB "$root/preflight/preflight.py" floor
    python3 -IB "$root/preflight/measurement_guards.py"
    python3 -IB "$root/preflight/dominant_work.py"
    if test "$side" = original; then
        if python3 -IB "$root/preflight/preflight.py" change > "$scratch/check" 2>&1; then
            echo "Expected the original preflight to miss the new requirements" >&2
            exit 1
        fi
        grep -q AssertionError "$scratch/check"
    else
        python3 -IB "$root/preflight/preflight.py" change
    fi
done
cmp "$scratch/original" "$scratch/candidate"
echo "Five checks passed. Model behavior remains unmeasured."
