# Releasing

How Garage Logbook versions, channels and releases work. The commit rules the
version is read from are in [CONTRIBUTING.md](CONTRIBUTING.md#commits), and
what users choose between is in [INSTALLING.md](INSTALLING.md#release-channels).

## Versions

Every release follows [Semantic Versioning 2.0.0](https://semver.org/). For an
app, the "public API" is whatever an existing install depends on: the data
volume, the configuration, the URLs, and the features.

| Bump | When | Examples |
| --- | --- | --- |
| **MAJOR** | Anything an existing install can't take without help | A migration an older version can't read back; a removed feature or setting; a renamed or removed environment variable; a changed volume path or port |
| **MINOR** | New, backward-compatible functionality, or a deprecation | A new feature, setting or page; a new optional environment variable |
| **PATCH** | Backward-compatible fixes only | A bug fix, a performance fix, a security fix with no behavior change |

`tools/next-version.sh --why` reads the Conventional Commit types since the
last release and says which bump they call for: `!` or a `BREAKING CHANGE:`
footer is major, `feat` is minor, `fix`, `perf` and `revert` are patch. It
cannot see everything, so read the commits too: a `fix` that changes the
schema irreversibly is still MAJOR.

**Before any release, say plainly if the requested version does not fit** what
the commits since the last tag contain, and what SemVer calls for instead. The
maintainer decides; a mismatch has to be a decision, not an accident. A
release with no features is a patch. A version never counts backwards, and a
released version is never reused.

## Channels and cadence

| | Branch | Version | Docker tags | GitHub release |
| --- | --- | --- | --- | --- |
| Development | `main` | the last stable, plus the changelog's "Unreleased" section | none | none |
| Beta | `beta` | `X.Y.0-beta.K` | `:X.Y.0-beta.K`, `:beta` | prerelease |
| Stable | `main` | `X.Y.Z` | `:X.Y.Z`, `:X.Y`, `:latest` | release |
| Urgent patch | `stable-X.Y` | `X.Y.Z+1` | as stable | release |

1. **Work lands on `main`.** Every user-visible change adds a line to the
   "## Unreleased" section of [CHANGELOG.md](../CHANGELOG.md), written from the
   user's side, under the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
   headings: `### Added` for features, `### Changed`, `### Fixed`.
2. **Beta is the gate, not a copy.** "Ship it to beta" merges `main` into
   `beta` and publishes `X.(N+1).0-beta.K`, where N is the current stable
   minor and K counts up. Whatever is on main, whenever the maintainer asks. A
   beta never moves `:latest`.
3. **Stable only when the maintainer says so.** "Ship it to stable" promotes
   what the latest beta carried. If `main` has commits since that beta, ask
   whether to include them untested or cut another beta first.
4. **Patches are for urgent fixes only:** a crash, data loss, a security
   hole, an install that can't start or can't sign anyone in. See
   [Urgent patches](#urgent-patches).
5. **No catch-up beta after a stable.** The next beta after `0.N.0` is
   `0.(N+1).0-beta.1`, cut from main when asked.
6. **A bare "ship" or "ship it" is ambiguous.** Ask: beta or stable?

## Before any release

- The changelog's "Unreleased" section holds every user-visible change.
- `python3 tools/check-docs.py` passes ([Documentation](CONTRIBUTING.md#documentation)).
  `prepare-release.sh` runs it and stops if it fails.
- `tools/next-version.sh --why` agrees with the version (see [Versions](#versions)).
- `git log origin/main..main --format=%B | grep -iE 'anthropic|claude'`
  prints nothing. The `pre-push` hook checks the same thing.

## Ship it to beta

```sh
tools/prepare-release.sh beta          # version from next-version.sh beta
git push origin main beta vX.Y.0-beta.K
tools/release-notes.sh X.Y.0-beta.K > /tmp/notes-X.Y.0-beta.K.md   # then shorten it
gh release create vX.Y.0-beta.K --prerelease --title "vX.Y.0-beta.K" --notes-file /tmp/notes-X.Y.0-beta.K.md
tools/publish-image.sh X.Y.0-beta.K
git checkout main
```

`prepare-release.sh beta` checks out `beta` (creating it the first time),
merges `main`, moves main's "Unreleased" entries under the beta's version, sets
the version, commits `chore(release): X.Y.0-beta.K`, tags it and stops.
`--prerelease` always, so `releases/latest` keeps pointing at stable.

## Ship it to stable

```sh
tools/prepare-release.sh stable        # version from next-version.sh
git push origin main vX.Y.Z            # main before the tag
tools/release-notes.sh X.Y.Z > /tmp/notes-X.Y.Z.md                 # then shorten it
gh release create vX.Y.Z --title "vX.Y.Z" --notes-file /tmp/notes-X.Y.Z.md
tools/publish-image.sh X.Y.Z
```

`prepare-release.sh stable` moves the "Unreleased" entries under the version,
sets it in `app.py` and the `Dockerfile`, commits
`chore(release): X.Y.Z`, tags `vX.Y.Z` and stops. Push `main` before the tag,
so the tag never points at a commit main doesn't have. Then reply to and
close the issues the release fixes, and trim the Releases page (below).

## Urgent patches

1. Fix it on `main` first, in its own commit, so it cherry-picks cleanly.
2. Cut the branch lazily, from the last release tag, never from main:
   `git branch stable-X.Y vX.Y.Z` (skip if it exists).
3. `git checkout stable-X.Y && git cherry-pick <sha>`, add the changelog line
   to an "Unreleased" section there, then `tools/prepare-release.sh stable`.
4. Publish as for a stable, pushing `stable-X.Y` instead of `main`.
5. Merge `stable-X.Y` back into `main`, so the changelog entry survives.
6. Ship a beta from main alongside, so beta never lacks a fix stable has.
7. Never delete a `stable-X.Y` branch: patch commits may exist only there.

## Release notes

The release title is the version and nothing else: `vX.Y.Z`. The body starts
from `tools/release-notes.sh`, which takes the version's CHANGELOG.md section
under the release headings (Added becomes New features, Changed becomes
Changes, Fixed becomes Fixes) and adds the compare link. Before
`gh release create`, shorten every line to a few words and its issue; the
changelog keeps its full sentences.

```
### New features:

- Saved vendors on the record form - (#12)

### Changes:

- Settings tabs fit on one line

### Fixes:

- photos lost when editing a record - (#18)

---

**Full changelog:** [v0.3.2...v0.4.0](https://github.com/hyprlab/garage-logbook/compare/v0.3.2...v0.4.0)
```

- Features start with a capital; fixes are lower case and name the bug that
  is gone. The issue, if any, ends the line as ` - (#N)`.
- Drop a heading with nothing under it. No introduction, no closing line, no
  commit list, and no bold except the `Full changelog:` label.
- An `@` only for people whose code, art or translation is in the release.
- Never hand the whole changelog to `gh release create`.

## The Releases page

Keep it short: the newest release of each `X.Y` line, plus the current beta.
Delete a superseded release and its tag only after the new one is published,
`releases/latest` points at it, and its notes were generated. Docker image
tags are never deleted: someone may have pinned one.
