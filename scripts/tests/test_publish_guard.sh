#!/usr/bin/env bash
# End-to-end test of the publish guard in a throwaway clone.
#
# The clone's remote "github" is a local bare repository: the real remotes are never contacted.
# The test tries what must be stopped (another ref, another author, planted values, a branch
# without the hook files, a forced push, a deletion) and then publishes through publish.py.
# Every check prints PASS or FAIL; the exit status is 1 when at least one failed.
#
# usage: bash scripts/tests/test_publish_guard.sh [repository]   (default: the repository this file is in)
# Needs git, bash and Python; takes about two minutes.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="${1:-$ROOT}"
PY="${PYTHON:-$(command -v python || command -v python3)}"
BASE="$(mktemp -d)"
S="$BASE/scratch"
LOG="$BASE/scratch.log"
mkdir -p "$S"
trap 'rm -rf "$BASE"' EXIT

pass() { echo "PASS  $1" >> "$LOG"; }
fail() { echo "FAIL  $1" >> "$LOG"; }
# run_expect <name> <allowed|blocked> <needle> -- <command...>; an empty needle accepts any output
run_expect() {
  local name="$1" want="$2" needle="$3"; shift 3
  [ "${1:-}" = "--" ] && shift
  local out code got needle_ok=0
  out=$("$@" 2>&1); code=$?
  got=blocked
  [ $code -eq 0 ] && got=allowed
  [ -z "$needle" ] && needle_ok=1
  printf '%s' "$out" | grep -q -F -- "$needle" && needle_ok=1
  if [ "$got" = "$want" ] && [ $needle_ok -eq 1 ]; then pass "$name"; else
    fail "$name (exit=$code, wanted $want and '$needle')"; printf '%s\n' "$out" | head -6 | sed 's/^/      /' >> "$LOG"; fi
}
public_refs() { git -C "$S/public.git" for-each-ref --format='%(refname:short) %(objectname:short)'; }
plant() {  # $1 = path; writes two values the guard must refuse, on one line
  "$PY" - "$1" <<'PY'
import sys
text = "log: C:" + chr(92) + "Users" + chr(92) + "someone" + chr(92) + "x and token ghp_" + "a" * 30 + "\n"
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write(text)
PY
}
check() { if [ "$1" = 0 ]; then pass "$2"; else fail "$2"; fi; }

git -c safe.directory='*' clone -q "$SRC" "$S/work" || { echo "FAIL  clone" >> "$LOG"; cat "$LOG"; exit 1; }
cd "$S/work" || exit 1
git config user.name Realmagnum
git config user.email realmagnum@gmail.com
git init -q --bare "$S/public.git"
git push -q "$S/public.git" "$(git rev-parse origin/github-public):refs/heads/main"
git remote add github "$S/public.git"
git fetch -q github
# the real repository has core.hooksPath pointing at the versioned directory: same here
git config core.hooksPath .githooks
VERSIONED_PRE_COMMIT=$(cat .githooks/pre-commit)
"$PY" scripts/install_hooks.py >/dev/null 2>&1
[ $? -eq 0 ] && pass "install_hooks.py runs in a fresh clone" || fail "install_hooks.py"
[ "$(cat .githooks/pre-commit)" = "$VERSIONED_PRE_COMMIT" ] && [ "$(head -1 .githooks/pre-push)" = "#!/bin/sh" ]
[ $? -eq 0 ] && pass "install_hooks.py leaves the versioned .githooks files alone" || fail "versioned hooks overwritten"
[ -f .git/hooks/pre-push ] && grep -q -F 'install_hooks.py' .git/hooks/pre-push
[ $? -eq 0 ] && pass "launchers landed in .git/hooks" || fail "launchers not in .git/hooks"
git status --short | grep -q . && fail "working tree dirty after install" || pass "working tree clean after install"
# the pre-commit launcher, run by Git itself: a file one byte above the limit must stop the commit
head -c 26214401 /dev/zero > big.bin
git add -f big.bin
out=$(git commit -q -m "test: a file above the limit" 2>&1); code=$?
[ $code -ne 0 ] && printf '%s' "$out" | grep -q -F 'Commit blocked'
[ $? -eq 0 ] && pass "pre-commit blocks a file one byte above 25 MiB" || fail "pre-commit let the large file through (exit=$code)"
git reset -q --hard HEAD
rm -f big.bin
"$PY" scripts/repo_check.py 2>&1 | grep -q -F '[ OK ] hooks'
[ $? -eq 0 ] && pass "repo_check sees the installed launcher" || fail "repo_check does not see the installed launcher"
BEFORE=$(public_refs)
echo "public main before: $BEFORE" >> "$LOG"
[ "$(git branch --show-current)" = "main" ]; check $? "clone is on main"

# ---- pushes that must be stopped, from main
run_expect "F: a remote that is not the mirror is not checked" allowed "" \
  -- sh -c '"$0" scripts/publish_check.py --hook origin "$1" </dev/null' "$PY" "$SRC"
# a commit with another author, made here: the test must not depend on an old branch existing
git switch -q --detach main
echo old > docs/old.md
git add docs/old.md
git -c user.name="Someone Else" -c user.email=someone@example.invalid commit -q -m "test: commit with another author"
OLD_COMMIT=$(git rev-parse HEAD)
git switch -q main
git branch -q side
run_expect "A: a commit with another author under a ref that is not main" blocked "[ref] refs/heads/c4" \
  -- git push github "$OLD_COMMIT:refs/heads/c4"
run_expect "B: private main forced onto the public main" blocked "[identity]" \
  -- git push --force github main:refs/heads/main
run_expect "G: deleting the public main" blocked "not deleted" -- git push github :refs/heads/main
run_expect "H: main under a second ref name" blocked "[ref] refs/heads/backup" \
  -- git push github main:refs/heads/backup
run_expect "I: forced --all with two branches: every record is checked" blocked "[ref] refs/heads/side" \
  -- git push --force github --all
[ "$(public_refs)" = "$BEFORE" ]; check $? "blocked pushes left the public repository unchanged"

# ---- the gap: a branch whose tree carries neither the hook nor the checker
git switch -q -c old-public github/main
[ ! -e .githooks/pre-push ] && [ ! -e scripts/publish_check.py ]; check $? "Z0: old-public has no hook files in its tree"
echo note > docs/note.md
git add docs/note.md
git -c user.name="Someone Else" commit -q -m "test: wrong author from an old tree"
run_expect "Z1: wrong author pushed from a branch without the hook files" blocked "[identity]" \
  -- git push github old-public:refs/heads/main
git -c user.name=Realmagnum commit -q --amend --no-edit --reset-author
plant docs/planted.md
git add docs/planted.md
git commit -q -m "test: planted values from an old tree"
out=$(git push github old-public:refs/heads/main 2>&1); code=$?
ok=1
[ $code -ne 0 ] || ok=0
printf '%s' "$out" | grep -q -F '[github-token] docs/planted.md' || ok=0
printf '%s' "$out" | grep -q -F '[windows-profile-path] docs/planted.md' || ok=0
printf '%s' "$out" | grep -q -F 'someone' && ok=0
printf '%s' "$out" | grep -q -F 'ghp_' && ok=0
[ $ok -eq 1 ]; check $? "Z2: planted values blocked from a branch without the hook files; neither value is echoed"
[ $ok -eq 1 ] || printf '%s\n' "$out" | head -8 | sed 's/^/      /' >> "$LOG"
[ "$(public_refs)" = "$BEFORE" ]; check $? "public repository still unchanged"

# ---- the publish command, from main
git switch -q main
git branch -q -D old-public side
plant docs/planted.md
git add docs/planted.md
git commit -q -m "test: planted values on main"
run_expect "C: publish.py refuses a tree with forbidden values" blocked "[github-token] docs/planted.md" \
  -- "$PY" scripts/publish.py
git reset -q --hard HEAD~1
git config user.name "Someone Else"
run_expect "D: publish.py refuses a wrong identity" blocked "next commit" -- "$PY" scripts/publish.py
git config user.name Realmagnum
echo scratch > docs/dirty.md
run_expect "D2: publish.py refuses a dirty tree" blocked "not clean" -- "$PY" scripts/publish.py
rm docs/dirty.md
[ "$(public_refs)" = "$BEFORE" ]; check $? "refusals left the public repository unchanged"

OLD_TIP=$(echo "$BEFORE" | awk '{print $2}')
run_expect "E: publish.py publishes; the hook checks and passes" allowed "publish_check: OK" -- "$PY" scripts/publish.py
git fetch -q github
[ -z "$(git diff --stat main github/main)" ]; check $? "E: public tree equals the private main tree"
[ "$(git log -1 --format='%an <%ae>' github/main)" = "Realmagnum <realmagnum@gmail.com>" ]; check $? "E: public commit carries the required author"
[ "$(git rev-parse --short github/main^)" = "$OLD_TIP" ]; check $? "E: new public commit sits on top of the previous public main"
[ "$(git branch --show-current)" = "main" ]; check $? "E: no branch was switched"
[ "$(git rev-parse github-public)" = "$(git rev-parse github/main)" ]; check $? "E: github-public is on github/main"
run_expect "E2: second run has nothing to publish" allowed "nothing to publish" -- "$PY" scripts/publish.py
echo "public main after: $(public_refs)" >> "$LOG"

cat "$LOG"
grep -q '^FAIL' "$LOG" && exit 1
exit 0
