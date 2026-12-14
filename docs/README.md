# Garage Logbook documentation

- **[FEATURES.md](FEATURES.md):** everything the app does.
- **[DOCUMENTATION.md](DOCUMENTATION.md):** configuration, users and
  permissions, currency and units, sign-in protection, reverse proxies,
  backups, and what the app keeps and sends.
- **[INSTALLING.md](INSTALLING.md):** installing step by step, updating, and
  the release channels.
- **[BUILDING.md](BUILDING.md):** building the image from source, running
  without Docker, and what is where.
- **[CONTRIBUTING.md](CONTRIBUTING.md):** how to help, and the conventions for
  commits, documentation, prose, credit and issue replies.
- **[RELEASING.md](RELEASING.md):** versions, the beta and stable channels,
  the ship procedure and release notes.
- **[SECURITY.md](SECURITY.md):** reporting a vulnerability privately.
- **[LICENSE.md](LICENSE.md):** the license and third-party notices.

Also at the top of the repository: [CHANGELOG.md](../CHANGELOG.md).

`data/repo/` holds the artwork the README uses, and
`python3 tools/check-docs.py` checks that all of it still hangs together:
links, anchors, this index, and where each kind of thing belongs
([CONTRIBUTING.md](CONTRIBUTING.md#documentation)).
