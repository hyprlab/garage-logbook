#!/usr/bin/env bash
# Prepare a release commit and tag, locally. Pushes nothing.
#
#   tools/prepare-release.sh beta [VERSION]     # on main: merges main into beta
#   tools/prepare-release.sh stable [VERSION]   # on main, or on stable-X.Y for a patch
#
# VERSION defaults to what tools/next-version.sh says SemVer calls for. If one
# is given and it disagrees, the script stops and says why: the version is the
# maintainer's call, but a mismatch has to be a decision, not an accident.
# Set FORCE_VERSION=1 to go ahead with a version that disagrees.
#
# The release's changelog is the "## Unreleased" section of CHANGELOG.md,
# written as the work lands. A stable moves its entries under a new
# "## [VERSION] - DATE" heading, leaving "## Unreleased" empty above it; a beta
# does the same on the beta branch only, so main keeps collecting under
# "Unreleased". It stops first if tools/check-docs.py finds a problem in the
# documentation. Afterwards: review, then the publish steps in
# docs/RELEASING.md.
set -euo pipefail
cd "$(dirname "$0")/.."

CHANNEL="${1:?usage: tools/prepare-release.sh beta|stable [VERSION]}"
WANT="${2:-}"
CHANGELOG=CHANGELOG.md

[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "The working tree has uncommitted changes." >&2; exit 1; }
[ "$(git config core.hooksPath)" = "tools/git-hooks" ] || { echo "Run: git config core.hooksPath tools/git-hooks" >&2; exit 1; }
# A stable-X.Y branch cut from an older tag may predate the checker.
if [ -f tools/check-docs.py ]; then
    python3 tools/check-docs.py >/dev/null || { python3 tools/check-docs.py >&2 || true; echo "Fix the documentation before releasing." >&2; exit 1; }
fi

branch=$(git symbolic-ref --short HEAD)
case "$CHANNEL" in
    beta)   [ "$branch" = main ] || { echo "Prepare a beta from main (you are on $branch)." >&2; exit 1; } ;;
    stable) [[ "$branch" = main || "$branch" == stable-* ]] || { echo "A stable ships from main or stable-X.Y." >&2; exit 1; } ;;
    *) echo "beta or stable" >&2; exit 1 ;;
esac
# Nothing user-visible (style, docs, ...) suggests no version at all; a
# maintainer can still ship it, as a patch, by naming one with FORCE_VERSION=1.
if ! SUGGESTED=$(tools/next-version.sh "$CHANNEL"); then
    { [ -n "$WANT" ] && [ "${FORCE_VERSION:-0}" = 1 ]; } || exit 2
    SUGGESTED=""
fi

VERSION="${WANT:-$SUGGESTED}"
if [ "${VERSION%-beta.*}" != "${SUGGESTED%-beta.*}" ] && [ "${FORCE_VERSION:-0}" != 1 ]; then
    echo "SemVer calls for $SUGGESTED, not $VERSION. The commits that decide it:" >&2
    tools/next-version.sh "$CHANNEL" --why >/dev/null || true
    echo "Rerun with FORCE_VERSION=1 if $VERSION is deliberate." >&2
    exit 1
fi
case "$CHANNEL" in
    beta)   [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+-beta\.[1-9][0-9]*$ ]] || { echo "'$VERSION' is not X.Y.Z-beta.K." >&2; exit 1; } ;;
    stable) [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "'$VERSION' is not X.Y.Z." >&2; exit 1; } ;;
esac
if git rev-parse -q --verify "refs/tags/v$VERSION" >/dev/null; then
    echo "v$VERSION already exists." >&2
    exit 1
fi

# Move the changelog's "Unreleased" entries under the version's heading.
# Refuses an empty or missing section: a release with nothing to tell users
# has no entry to show.
name_unreleased() {
    python3 - "$1" "$CHANGELOG" <<'PY'
import datetime, re, sys, pathlib
version, path = sys.argv[1], pathlib.Path(sys.argv[2])
t = path.read_text(encoding="utf-8")
m = re.search(r"^## Unreleased[ \t]*\n(.*?)(?=^## |\Z)", t, re.M | re.S)
if not m or not re.search(r"^- ", m.group(1), re.M):
    sys.exit(f'{path} has no "## Unreleased" section with entries in it. Write them first.')
today = datetime.date.today().isoformat()
section = f"## Unreleased\n\n## [{version}] - {today}\n\n{m.group(1).strip()}\n\n"
path.write_text(t[:m.start()] + section + t[m.end():], encoding="utf-8")
PY
}

if [ "$CHANNEL" = beta ]; then
    # The beta branch is main plus one release commit. The version lines and
    # the changelog conflict on every merge, so neither is trusted to it: the
    # changelog is main's copy with its Unreleased entry renamed to this beta.
    # Earlier beta entries disappear, superseded by this one, which carries
    # everything the coming stable will.
    if git rev-parse -q --verify refs/heads/beta >/dev/null; then
        git checkout -q beta
        git merge -q --no-edit -X theirs main
    else
        git checkout -q -b beta
    fi
    git show main:"$CHANGELOG" > "$CHANGELOG"
    if ! name_unreleased "$VERSION"; then
        git checkout -q -- . && git checkout -q main
        exit 1
    fi
else
    name_unreleased "$VERSION"
fi
sed -i "s/^APP_VERSION = .*/APP_VERSION = \"$VERSION\"/" app.py
sed -i "s/^LABEL org.opencontainers.image.version=\".*\"/LABEL org.opencontainers.image.version=\"$VERSION\"/" Dockerfile

# At least make sure the release as tagged still parses: the entry point,
# which carries the version, and every module of the garage package.
python3 -c 'import ast, pathlib; [ast.parse(p.read_text(encoding="utf-8")) for p in [pathlib.Path("app.py"), *pathlib.Path("garage").glob("*.py")]]'

git add app.py Dockerfile "$CHANGELOG"
git commit -q -m "chore(release): $VERSION"
git tag -a "v$VERSION" -m "$VERSION"
echo
echo "==> v$VERSION committed and tagged on $(git symbolic-ref --short HEAD). Nothing is pushed."
echo "    Review: git show --stat HEAD && tools/release-notes.sh $VERSION"
echo "    Then follow docs/RELEASING.md."
