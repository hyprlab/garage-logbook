# Documentation

How to set up and run the parts of Garage Logbook that need more than a
click. The [README](../README.md) covers installing in short,
[INSTALLING.md](INSTALLING.md) in full, and [FEATURES.md](FEATURES.md) lists
what the app does.

**Contents**

- [Configuration](#configuration)
- [Users and permissions](#users-and-permissions)
- [Currency and units](#currency-and-units)
- [Sign-in protection](#sign-in-protection)
- [Behind a reverse proxy](#behind-a-reverse-proxy)
- [Backup and restore](#backup-and-restore)
- [Privacy](#privacy)

## Configuration

Everything is set in `.env`, beside the compose file. The
[`.env.example`](../.env.example) template describes each setting.

| Variable | Required | What it does | Default |
| --- | --- | --- | --- |
| `SECRET_KEY` | No | Signs the sign-in sessions. Changing it signs everyone out. A placeholder from an older template is ignored, with a warning in the log. The sign-in cookie is named after the key so that other apps at the same address don't sign this one out | Generated on the first start and kept in `/data/.secret_key` |
| `APP_PORT` | No | The port the app listens on | `5000` |
| `IMAGE_TAG` | No | The release channel or version: `latest`, `beta` or a version ([channels](INSTALLING.md#release-channels)) | `latest` |
| `DATABASE_PATH` | No | The database inside the container | `/data/garage_logbook.db` |
| `UPLOAD_FOLDER` | No | Photos and receipts inside the container | `/data/uploads` |

After changing `.env`, run `docker compose up -d` to apply it.

## Users and permissions

Each user has their own garage: the vehicles and records one user adds are
not shown to another. Admins are the exception. They see every vehicle, with
its owner's name on it, which suits a household or a team that shares one
install. Admins add users in **Settings, Users**.

There are two roles:

- **Admin:** everything, for every user's vehicles, plus managing users,
  sign-in protection and backups.
- **Editor:** their own vehicles and those shared with them, with the
  permissions an admin gives them in **Settings, Users, Edit**:

| Permission | Default | Allows |
| --- | --- | --- |
| Add vehicles | On | Adding vehicles |
| Edit vehicles | On | Changing vehicles |
| Delete vehicles | On | Deleting vehicles, with all their records |
| Add records | On | Adding service records and reminders |
| Edit records | On | Changing records and reminders, and converting units |
| Delete records | On | Deleting records and reminders |
| Import records | Off | Importing records from CSV |
| Export records | On | Exporting records to CSV and PDF |
| Edit shared vehicles | Off | Changing the details of a vehicle shared with them, with Edit vehicles also on |

An admin can share a vehicle with editors who do not own it, for a fleet or a
shop where several people service the same vehicles. Choose who in the
vehicle's **Edit vehicle** form, under **Shared with**, or choose a user's
vehicles under **Shared vehicles** in **Settings, Users, Edit**. A shared
vehicle shows its owner's name. The editors it is shared with work on its
records and reminders with their own permissions; they change the vehicle
itself only with **Edit shared vehicles**, and only its owner or an admin
deletes it.

An admin changes a vehicle's owner in the same form, under **Owner**. The new
owner gets the vehicle with all its records, photos and reminders. The
previous owner no longer sees it, unless the admin also ticks them under
**Shared with**.

To add many vehicles at once, an admin uses **Settings, Import vehicles** with
a CSV file that has a header row, in the same steps as importing records:
choose the file, match its columns to fields, then check the preview. Year,
Make and Model are required. VIN, Purchase date, Owner and Shared with are
optional; Owner and Shared with take usernames, several separated by
semicolons. A vehicle with no owner belongs to the admin importing it. A row
with a problem, such as an unknown username or a VIN already in the garage,
is left out.

The `admin` account made on the first start has the password `admin`, and
must choose a new one at its first sign-in.

## Currency and units

Each user picks a currency and a distance unit in **Settings, Units**. The
list holds every currency in use today. Distances are miles or kilometers.
Both apply to the app and to exported PDFs.

Changing either, with records or reminders already logged, asks what to do
with them:

- **Convert values** changes the numbers on your own vehicles. Odometer
  readings and reminder intervals are multiplied or divided by 1.609344 and
  rounded to whole miles or kilometers. Every cost, part, labor, shipping, tax
  and estimate is multiplied by an exchange rate you type in, such as
  `1 USD = 0.92 EUR`, and rounded to the new currency's decimals. One rate
  applies to every amount, old and new. Converting needs the Edit records
  permission.
- **Relabel only** keeps the numbers and changes the unit beside them. Choose
  it when the values were entered in the new unit to begin with.

Other users' vehicles are never converted, even by an admin. Each user's
choice is their own, so an admin looking at another user's vehicle sees its
numbers labeled in the admin's units.

## Sign-in protection

Admins can add a [Cloudflare Turnstile](https://developers.cloudflare.com/turnstile/)
check to the sign-in page, in **Settings, Sign-in protection**:

1. Add a Turnstile widget for your domain in the Cloudflare dashboard.
2. Enter its site key and secret key in Settings.
3. Complete the test check. Protection turns on only once it passes.

The server confirms each sign-in with Cloudflare, so it needs outbound HTTPS
to `challenges.cloudflare.com`. If the keys stop working and nobody can sign
in, turn the check off from the server:

```sh
docker exec garage-logbook flask --app app turnstile-off
```

Restoring a backup also turns it off, since the backup may come from another
domain.

## Behind a reverse proxy

Point Nginx, Caddy, Nginx Proxy Manager or any other proxy at the port in
`APP_PORT`. The app needs no settings of its own for it. A proxy that limits
upload size, such as Cloudflare's, still allows a restore, which uploads in
pieces of up to 90 MB. Other uploads, such as a record's photos and
receipts, are up to 32 MB at a time.

## Backup and restore

### From Settings

Admins can download a backup in **Settings, Backup and restore**. It is one
zip with every user, vehicle, record, reminder and setting, plus all photos
and receipts.

Restoring a backup, from the same page, replaces everything in the install
with what is in it. Everyone is signed out and signs in again with the
accounts from the backup, and sign-in protection is turned off. A backup made
by a newer version needs the install updated first.

### From the server

The `garage-data` volume holds the same things, and the key that signs the
sessions if the app generated it, so keep a copy private. To copy it to a file
in the current directory:

```sh
docker compose stop
docker run --rm -v garage-logbook_garage-data:/data -v "$(pwd)":/backup \
  alpine tar czf /backup/garage-logbook-backup.tar.gz -C /data .
docker compose up -d
```

And to put it back, replacing what is in the volume:

```sh
docker compose stop
docker run --rm -v garage-logbook_garage-data:/data -v "$(pwd)":/backup \
  alpine sh -c "rm -rf /data/* && tar xzf /backup/garage-logbook-backup.tar.gz -C /data"
docker compose up -d
```

The volume's name is the directory's name followed by `_garage-data`; if the
compose file is in a directory other than `garage-logbook`, adjust it
(`docker volume ls` lists them).

## Privacy

- **What is stored:** users, vehicles, records, reminders, vendors and
  settings in an SQLite database, and photos and receipts as files, all in
  the `garage-data` volume. Passwords are stored as salted PBKDF2 hashes.
- **What leaves the server:** nothing, unless sign-in protection is on. Then
  the sign-in page loads Cloudflare's Turnstile script, and the server sends
  each sign-in's check to Cloudflare to confirm it.
- **What is not there:** telemetry, analytics, update checks, or requests to
  any AI service. The fonts are served from the app itself.

Links in Settings, About open the GitHub page for the release, the source and
the issues, only when you click them.
