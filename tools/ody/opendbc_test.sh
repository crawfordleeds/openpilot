#!/usr/bin/env bash
# Run opendbc's full suite (lint, safety C tests, MISRA, car tests incl. test_odyssey_port.py) on a branch or commit of
# prehkopf/opendbc, in a standalone Linux clone. Needs the compiled safety library, so Linux/WSL only.
# usage: opendbc_test.sh [ref] [dir] [source]   ref = branch or commit (default ody-next), dir = clone (default ~/opendbc), source = remote or local repo path to fetch from (default origin)
set -e
REF=${1:-ody-next}
DIR=${2:-$HOME/opendbc}
SRC=${3:-origin}
SHIM="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/opendbc_shim"
export PATH="$HOME/.local/bin:$PATH"
[ -d "$DIR" ] || git clone https://github.com/prehkopf/opendbc.git "$DIR"
cd "$DIR"
git -c uploadpack.allowAnySHA1InWant=true fetch -q "$SRC" "$REF"
git checkout -q -f --detach FETCH_HEAD
source ./setup.sh
echo "$SHIM" > "$(ls -d .venv/lib/python3*/site-packages)/op_shim.pth"
git log --oneline -1
status=0
./test.sh > "$DIR/test.log" 2>&1 || status=$?
if [ "$status" = 0 ]; then echo "test.sh OK"; else echo "test.sh FAILED (exit $status), see $DIR/test.log"; fi
grep -E "^Ran|^FAILED|^OK|All good|passed|failed" "$DIR/test.log" | tail -8 || true
exit "$status"
