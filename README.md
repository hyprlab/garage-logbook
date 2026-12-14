<p align="center">
  <img src="static/garage-logbook_logo.png" width="120" alt="Garage Logbook logo">
</p>

<h1 align="center">Garage Logbook</h1>

<p align="center">
  A self-hosted service log for your vehicles.
</p>

<p align="center">
  <a href="https://hyprlab.co">Website</a> ·
  <a href="docs/FEATURES.md">Features</a> ·
  <a href="docs/DOCUMENTATION.md">Documentation</a> ·
  <a href="https://github.com/hyprlab/garage-logbook/releases">Releases</a> ·
  <a href="https://hub.docker.com/r/hyprlab/garage-logbook">Docker Hub</a>
  <br>
  <img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-blue">
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="data/repo/screenshot-dark.png">
    <img src="data/repo/screenshot.png" width="900" alt="Garage Logbook showing the dashboard">
  </picture>
</p>

---

Garage Logbook keeps the service history of your vehicles: what was done,
when, at what mileage, by whom and for how much, with the photos and receipts.
It runs in one Docker container, keeps everything in one volume, and sends no
telemetry or analytics.

## Features

- Several users, each with their own garage. Admins see every vehicle and
  choose what each editor may do.
- Service records with the date, odometer, vendor, cost, notes, links, photos
  and PDF receipts. A cost can be itemized into parts, labor, shipping and tax.
- Service reminders count down by distance or by time, and logging the work
  restarts them.
- A dashboard with spending by month and by type, and what is overdue or due
  soon across every vehicle.
- Export a vehicle's history, or chosen records, as printable PDFs with the
  receipts attached.
- Import records from CSV with field mapping and a preview, and export them
  back to CSV.
- Any currency, and miles or kilometers, with an option to convert what is
  already logged.
- Back up the whole install to one zip from Settings, and restore it on
  another.
- An optional Cloudflare Turnstile check on the sign-in page.
- Light and dark themes that can follow the system, on desktop and phone.

**[All features →](docs/FEATURES.md)**

## Installing

Garage Logbook needs Docker with Docker Compose. Download the compose file and
the environment template, set a secret key, and start it:

```sh
mkdir garage-logbook && cd garage-logbook
curl -O https://raw.githubusercontent.com/hyprlab/garage-logbook/main/docker-compose.yml
curl -o .env https://raw.githubusercontent.com/hyprlab/garage-logbook/main/.env.example
sed -i "s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" .env
docker compose up -d
```

Open `http://localhost:5000` and sign in as `admin` with the password
`admin`; you are asked to choose a new password straight away.

The step-by-step version, updating and the beta channel are in
[docs/INSTALLING.md](docs/INSTALLING.md). To build the image yourself, see
[docs/BUILDING.md](docs/BUILDING.md).

## Documentation

| | |
| --- | --- |
| [Features](docs/FEATURES.md) | The full feature list |
| [Documentation](docs/DOCUMENTATION.md) | Configuration, users and permissions, units, sign-in protection, proxies, backups, privacy |
| [Installing](docs/INSTALLING.md) · [Building](docs/BUILDING.md) | Installing, updating, the beta channel and building from source |
| [Contributing](docs/CONTRIBUTING.md) · [Releasing](docs/RELEASING.md) | How to contribute, and how a release is made |
| [Security](docs/SECURITY.md) · [Licenses](docs/LICENSE.md) | Reporting a vulnerability, and third-party notices |
| [Changelog](CHANGELOG.md) | What changed in each release |

## Privacy

Everything Garage Logbook stores stays in its Docker volume on your server: the
database, photos and receipts. It sends no telemetry and makes no requests of
its own, except to Cloudflare to confirm a sign-in when Turnstile is turned on.
There is more in [Documentation](docs/DOCUMENTATION.md#privacy).

## AI notice

Garage Logbook is built by a human maintainer who uses generative AI as a
development tool. The maintainer decides what gets built, reviews the results,
tests every release and signs off on everything that ships. The app itself
contains no AI and makes no requests to AI services.

The app icon was made by [Jason M.](https://github.com/hyprlab), the
maintainer, without generative AI.

Bug reports and pull requests are welcome whether or not AI tools were
involved, and everything merged is reviewed by a person.

## Contributing

Garage Logbook is maintained by Hyprlab with the help of the open source
community. Bug reports, feature requests, design feedback and code are all
welcome, and a clear bug report is often as useful as a patch.
**[How to contribute →](docs/CONTRIBUTING.md)**

## Contact & support

- Website: [hyprlab.co](https://hyprlab.co)
- Issues: [github.com/hyprlab/garage-logbook/issues](https://github.com/hyprlab/garage-logbook/issues)
- Email: [hyprlab@proton.me](mailto:hyprlab@proton.me)
- Security issues: see [SECURITY.md](docs/SECURITY.md)
- [Buy me a coffee](https://buymeacoffee.com/hyprlab)

## License

Garage Logbook is free software, licensed under the **GNU Affero General Public
License v3.0 or later** ([AGPL-3.0-or-later](LICENSE)). The font and libraries
it bundles are listed in [docs/LICENSE.md](docs/LICENSE.md).

© 2026 Hyprlab
