# Contributing

Contributions are welcome, and not only code. If you use Garage Logbook and
something about it is wrong, awkward or missing, that report is worth as much
as a patch. This page is also the set of conventions anyone editing the
repository follows, human or AI.

## Ways in

- **Report a bug:** [open an issue](https://github.com/hyprlab/garage-logbook/issues).
  Say which version you run (Settings, About), what you did, and what
  happened instead. The container's log (`docker logs garage-logbook`) often
  settles it.
- **Suggest a feature:** an issue describing what you are trying to do, rather
  than the control you imagine, gets the best result.
- **Design and wording:** layout, interface and wording feedback are welcome
  as issues.
- **Code:** send a pull request; see below.
- **Security:** please report privately, following [SECURITY.md](SECURITY.md).

## Setting up

```sh
git config core.hooksPath tools/git-hooks     # once per clone or worktree
docker compose up -d --build                  # http://localhost:5000
```

The second command needs the override file described in
[BUILDING.md](BUILDING.md#building-the-image). The hooks enforce the commit
rules below. Without `core.hooksPath` they silently do nothing, so set it in
every clone and every worktree.

## Pull requests

- Branch from `main` and keep the change to one subject.
- Rebuild and try it in the browser before opening the pull request, in the
  light and the dark theme, and at a phone's width if it touches the layout.
- Match the surrounding code: comments say *why*, not *what*. The server is
  the `garage/` package, one module per concern
  ([which](BUILDING.md#what-is-where)); `app.py` only starts it and carries
  the version. The client is `static/js/`, one script per concern, loaded in
  order by `templates/index.html`; the styles `static/css/`, one stylesheet
  per part, over the UI kit's; the pages `templates/`, built from
  `templates/partials/`.
- The look every Hyprlab app shares (the palette, controls, sidebar,
  settings window, dialogs and toasts) is the UI kit in `static/ui/` and
  `templates/ui/`, copied from Hyprapp (hyprlab/hyprapp). Change it there,
  never here: `tests/test_ui_kit.py` fails when a copy is edited, and
  `tools/ui-kit.py sync` in Hyprapp brings a new version in.
- A change to the server keeps its tests passing and adds tests for what it
  changes: `.venv/bin/python -m pytest -q`, after
  `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`.
- `tools/check.sh` runs everything a change must pass: ruff, the code shape
  budgets (`tools/check-code.py`, set in `pyproject.toml`), the docs check,
  the commit messages, the tests and a Docker build.
- A user-visible change adds a line to the "## Unreleased" section of
  [CHANGELOG.md](../CHANGELOG.md) ([how](RELEASING.md#channels-and-cadence)).
- There's no CLA. By opening a pull request you agree your contribution ships
  under the [AGPL-3.0-or-later](../LICENSE), and that it may be adapted before
  it lands.

## Commits

**The history is the maintainer's.** Commits carry no AI tool attribution: no
`Co-Authored-By:` line for Claude or any other assistant, no "Generated with"
footer, no session line, in a commit, a tag message, a pull request body or a
release body. The [AI notice](../README.md#ai-notice) covers how the project is
built, once, for the whole repository. One stray trailer puts the tool on
GitHub's Contributors panel, and removing it again means rewriting history.

A `Co-Authored-By:` trailer is still how a **person** is credited, with the
GitHub noreply address that resolves to their profile (see [Credit](#credit)).

Subjects follow [Conventional Commits](https://www.conventionalcommits.org):
`type(area): summary`, lower case after the colon, imperative, no full stop,
72 characters at most and ideally nearer 50.

- Types: `feat`, `fix`, `perf`, `refactor`, `docs`, `build`, `ci`, `test`,
  `style`, `chore`, `revert`. A `!` after the type (`feat(db)!:`) marks a
  breaking change. The type is not decoration: `tools/next-version.sh` reads
  it to decide the next version ([Versions](RELEASING.md#versions)).
- The area is where the change lives: `auth`, `vehicles`, `records`,
  `reminders`, `dashboard`, `import`, `settings`, `users`, `ui`, `db`,
  `docker`, `docs`, `release`. Leave it out only when there is no single place.
- An issue number goes at the end: `fix(records): keep photos on edit (#12)`.
- Releases: `chore(release): 1.6.0`.

The body is optional and short: why the change exists, never what the diff
already says, in factual language with no marketing, no emoji and no em
dashes. Past 100 words the detail belongs in `docs/` or the changelog, or the
commit wants splitting. **Each body paragraph is one line, not wrapped:**
GitHub keeps every line break in a body, so text wrapped at 72 breaks a second
time on a phone. Write it with `git commit -F -` and a heredoc.

`tools/git-hooks/commit-msg` refuses the attribution lines, em dashes, a
subject without a type, and an overlong subject or body. `pre-push` refuses to
publish any commit or tag carrying attribution. `pre-commit` refuses
`CLAUDE.md` and `.claude/`, which are local only: listed in
`.git/info/exclude`, never committed.

## Documentation

Documentation lives in `docs/`, one subject per file, listed in
[docs/README.md](README.md). The [README](../README.md) is the front door:
what the app is, ten or so features, how to install it, and links. It stays
under 180 lines, so a change that documents something goes where that
something already lives:

| What you have | Where it goes |
| --- | --- |
| A feature worth pitching | [FEATURES.md](FEATURES.md); the README's list only if it displaces a bullet already there |
| How to set something up, or use it | [DOCUMENTATION.md](DOCUMENTATION.md) |
| An install, update or channel caveat | [INSTALLING.md](INSTALLING.md) |
| A build dependency or step | [BUILDING.md](BUILDING.md) |
| A convention for anyone editing the repository | This page |
| A change to how releases are made | [RELEASING.md](RELEASING.md) |
| A bundled font or library | [LICENSE.md](LICENSE.md) |
| What changed in a release | [CHANGELOG.md](../CHANGELOG.md) |
| Artwork for the README or the docs | `data/repo/` (`docs/` holds Markdown only) |

The top level holds only `README.md` and `CHANGELOG.md`; every other page is
in `docs/`, `SECURITY.md` included, where GitHub finds it as readily. A new
page belongs in the docs index.

`python3 tools/check-docs.py` checks all of this, every relative link and
anchor included, in under a second. Run it after touching any `.md`; a release
does not go out while it fails.

## Prose style

Documentation, the changelog, release notes, UI text and issue replies:

- Factual, plain language. Say what the app does, not what it enables you to
  do. No marketing, no superlatives, no emoji, no em dashes: a colon, a comma
  or a full stop replaces them. The changelog is a record of what was written
  at the time and keeps any it has.
- American spelling: color, behavior, canceled, license.
- Changelog lines describe the change from the user's side. How it was built
  belongs in the commit.

## Credit

Outside pull requests land as commits on `main` made by the maintainer,
crediting the author with a trailer that uses their GitHub noreply address:

```
Co-Authored-By: Jane Doe <12345678+janedoe@users.noreply.github.com>
```

Get the id with `gh api users/<login> --jq .id`. An address taken from their
own commit may not be linked to their account, and then they never appear as a
contributor; that can't be fixed after a tagged release without rewriting
history. How the pull request is closed is under [Issue
replies](#issue-replies).

In release notes an `@` is for people whose code, art or translation is in the
release. Reporters and requesters are named without the `@`: an @ notifies
someone and reads as authorship.

## Issue replies

This covers comments on issues and on pull requests, the one that closes a
pull request included. People and agents follow different rules.

### People

Write in your own words: what changed, a screenshot, which build it will be
in. There is no set line, and `*Bot reply:*` is not for you: it only marks a
comment an agent wrote.

### Agents

Every comment an agent posts, on an issue or a pull request, starts with
`*Bot reply:*` in italics on its own line and a blank line, so it never reads
as the maintainer's own words. An agent only announces that a build carrying
the change is out, once that build is published, with exactly one of these
lines:

- An issue, at a beta: `X.Y.Z-beta.K has been released with this feature.` (or
  `with this fix.`). The issue stays open.
- An issue, at a stable: `X.Y.Z stable has been released with this feature.`
  (or `with this fix.`), then close the issue.
- A pull request: `This PR has shipped in <version>`. Only a translation's
  reply says more: the release it is in, what was changed and which strings
  are still untranslated.

```
*Bot reply:*

1.4.0 stable has been released with this fix.
```

Nothing else: no description of the change, no update command, no code block,
no thanks, no em dash. An agent writes any other reply only when the
maintainer asks for it, and then keeps it brief, with anything the user has to
do as a numbered list.

## AI-assisted contributions

Garage Logbook is built with AI assistance itself (see the
[AI notice](../README.md#ai-notice)), so patches written with AI tools are as
welcome as any other. Everything merged gets the same human review, and the
same rule applies either way: you are responsible for what your patch does.

## Releases

Versions, the beta and stable channels, the ship procedure and the format of
release notes are in [RELEASING.md](RELEASING.md).
