# Features

Everything Garage Logbook does. The [README](../README.md) has the short
version, and [DOCUMENTATION.md](DOCUMENTATION.md) covers setting things up.

**Contents**

- [Vehicles](#vehicles)
- [Service records](#service-records)
- [Service reminders](#service-reminders)
- [Dashboard](#dashboard)
- [Search and sorting](#search-and-sorting)
- [Exporting and importing](#exporting-and-importing)
- [Users and permissions](#users-and-permissions)
- [Settings](#settings)
- [Running it](#running-it)

## Vehicles

- Add, edit and delete vehicles with the year, make, model, VIN, purchase date
  and a photo.
- The sidebar lists every vehicle with its photo and a count of the reminders
  due, so any of them is one click away.
- A vehicle's page shows its highest odometer reading, how many records it
  has, what it has cost in total and on average, its records and its
  reminders.
- Photos can be HEIC, the format iPhones take them in. They are saved as JPEG,
  so every browser and the PDF export can show them.

## Service records

- Log maintenance, repairs, upgrades and inspections with the date, odometer,
  vendor, cost and notes.
- A cost is one amount, or itemized into parts, labor, shipping and tax that
  add up to it. Each part has its own vendor and cost.
- Attach several photos, shown in a gallery with a lightbox, and PDF receipts,
  invoices or estimates.
- Add links: where to buy a part, a diagram, the manual or a how-to video.
- Saved vendors: the Vendor field suggests them as you type, and a new vendor
  can be added from the field. Vendors are managed in Settings, Vendors.
- Duplicate a record to start the next one from it.
- Records open in a panel beside the page, which moves over to make room and
  stays in use. Drag the panel's edge to make it wider; it stays that wide.
- Every record has its own address, so reloading or bookmarking keeps your
  place.

## Service reminders

- Count down by distance ("transmission fluid every 30,000 miles") or by time
  ("brake fluid every 24 months").
- Reminders anchor to your service records: logging the work moves the next
  due point forward. When adding a record you choose which reminders to
  restart from its odometer reading or date.
- Each reminder shows how much is left, with a bar, and is marked due soon or
  overdue as the point approaches.
- An optional estimated cost, which the dashboard adds up for everything
  overdue or due soon.

## Dashboard

- Totals for the chosen period (all time, this year or this month): money
  spent, service records, vehicles and service due. Each can be hidden in
  Settings, Dashboard.
- Spending over the last 12 months, month by month, and spending by type.
- The reminders coming up next across every vehicle, recent service, and every
  vehicle at a glance.
- Log a record from the dashboard by choosing the vehicle.

## Search and sorting

- Search vehicles by year, make, model and VIN.
- Search records by title, vendor, notes, parts and links.
- Sort records by date, cost or mileage.

## Exporting and importing

- Export a vehicle's whole history as one PDF: totals, a table of every
  record, and each record's notes, parts, photos and links, with its receipts
  attached to the file.
- Tick records and export each as its own PDF; several arrive in one zip file.
- Export a vehicle's records to CSV, parts and links included.
- Import records from CSV: map the file's columns to fields, preview what will
  be imported, and see which rows would fail before anything is saved.
- Admins import vehicles from CSV the same way, each with its owner and the
  users it is shared with.

## Users and permissions

- Each user has their own garage. Nobody but an admin sees another user's
  vehicles, unless an admin shares one with them to log its service. Admins
  can also give a vehicle, with its records, to another user.
- Two roles. Admins see every vehicle, with its owner's name, and manage
  users. Editors work on their own vehicles, with the permissions an admin
  gives them ([the list](DOCUMENTATION.md#users-and-permissions)).
- The default admin account must change its password on first sign-in.
- An optional Cloudflare Turnstile check on the sign-in page, which turns on
  only after a test check with the keys passes.

## Settings

- Light and dark themes, or follow the system, with a theme button in the
  sidebar.
- Any currency in use today, and miles or kilometers. Changing either can
  convert what is already logged or only relabel it
  ([how](DOCUMENTATION.md#currency-and-units)).
- Settings are saved per user.

## Running it

- One Docker container, with SQLite and every upload in one volume.
- Back up the whole install to one zip from Settings, and restore it on
  another. The upload goes in pieces, so a restore works behind a proxy that
  limits uploads.
- A stable channel, a beta channel, or a pinned version, chosen with one
  setting ([INSTALLING.md](INSTALLING.md#release-channels)).
- Works on desktop, tablet and phone, and can be added to an iPhone or iPad
  home screen with its own icon.
