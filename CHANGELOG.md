# Changelog

All notable changes to Garage Logbook are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## Unreleased

## [1.10.0-beta.1] - 2026-12-30

The same app as 1.9.1, for installs on the beta channel.

### Fixed
- Security: an install whose `SECRET_KEY` was missing or still the placeholder could be signed in to as the admin without a password (GHSA-c5f2-7457-r75p). It now generates its own key and everyone signs in once more. If yours was one, look for accounts you don't know in Settings, Users and change every password.

## [1.9.1] - 2026-12-30

### Fixed
- Security: an install whose `SECRET_KEY` was missing or still the placeholder signed its sessions with a key published in the source, so anyone who could reach it could sign in as the admin without a password (GHSA-c5f2-7457-r75p). Such an install now generates its own key and everyone signs in once more. If yours was one, look for accounts you don't know in Settings, Users and change every password.

### Changed
- `SECRET_KEY` is optional. Left empty, a key is generated on the first start and kept with the database.

## [1.9.0] - 2026-12-29

### Changed
- Records, vehicles and reminders open in a panel beside the page, not over it. The page moves over to make room and stays in use, so you can look something up, or open another record, with a form open.
- The panel's left edge can be dragged to make it wider, and its width is remembered.
- Changes in a form that is closed, or left for another, can be brought back with Undo.

## [1.8.3] - 2026-12-29

### Changed
- Sign out asks first, just above your name in the sidebar.

## [1.8.2] - 2026-12-23

### Fixed
- Garage Logbook and another app at the same address on a different port no longer sign each other out. Everyone signs in once more after this update.

## [1.8.1] - 2026-12-18

### Fixed
- A switch inside a form field is drawn like any other switch, without a text field's border, padding and focus ring.

## [1.8.0] - 2026-12-17

### Changed
- The look now comes from the Hyprlab UI kit, shared with the other Hyprlab apps: neutral grey themes in place of the navy ones, the kit's sidebar, account card, settings window, menus, buttons and toasts, and a sign-in page without a card around it. Its colors are the kit's too, the accent included: slate in the light theme and yellow in the dark. Only the colors of record types and reminder states are its own.

## [1.7.0] - 2026-12-14

### Added
- Admins can share a vehicle with editors who do not own it, so they see it and log its service. Choose who on the vehicle's edit form, or choose a user's vehicles in Settings, Users. A new permission, Edit shared vehicles, also lets an editor change a shared vehicle's details; only its owner or an admin can delete it
- Admins can change a vehicle's owner on its edit form. The new owner gets the vehicle with all its records, photos and reminders
- Admins can add many vehicles at once in Settings, Import vehicles, from a CSV file. As with importing records, you match the file's columns to the year, make and model and, optionally, the VIN, purchase date, owner and the users to share each vehicle with, then check every row before anything is added

### Changed
- Settings, Import CSV is now called Import records, beside the new Import vehicles; the permission of the same name is renamed with it
- An import preview grows the settings window to fill the screen, so every column, including why a row has a problem, is in view

### Fixed
- Importing records from CSV refuses a date that does not exist, such as 13/40/2024, instead of saving it

## [1.6.2] - 2026-12-14

### Fixed
- Another website can no longer make changes in Garage Logbook through a signed-in browser. Requests that change something are refused unless they come from Garage Logbook's own pages, and the sign-in cookie is no longer sent with other sites' requests
- Installs that started before the Inspection record type can save parts and links again. An upgrade step had left those tables pointing at a table that no longer exists, so adding a part or a link failed
- Clearing a record's odometer or cost and saving now clears it; before, the old value came back
- A year, odometer or cost that is not a number is refused with a message saying so, instead of a server error
- Saving one setting no longer drops other settings saved before it
- For admins, a vehicle's page always shows whose vehicle it is; before, the owner appeared only some of the time
- The record form's odometer shows six digits in kilometers; its unit is now written short, "km" or "mi", so the number has room

## [1.6.1] - 2026-12-14

### Fixed
- Photos, receipts and vehicle pictures open only for the vehicle's owner and admins, and only they can delete a record's photo. Before, any signed-in user could open another user's file by its address or delete another user's photo by its number

## [1.6.0] - 2026-12-14

### Added
- Choose the currency and the distance unit in Settings, Units. Every currency in use today is in the list, and distances can be miles or kilometers. Costs, odometer readings, reminders and exported PDFs show the choice. When you change either, you can convert what is already logged on your vehicles, distances exactly and amounts at an exchange rate you enter, or keep the numbers and change only the label

## [1.5.0] - 2026-12-13

### Added
- Report an issue, in Settings > About, opens Garage Logbook's issues page on GitHub, and What's new opens the release notes for the installed version

### Changed
- Settings > About is a single plain column: the version, the license, and links to the release notes, the source code and the issue tracker, in place of the changelog and the list of technologies. The changelog is on GitHub, in CHANGELOG.md
- The account at the foot of the sidebar is a rounded card, with a larger, square avatar
- The chosen row in the sidebar and in Settings is a pill with a short accent bar halfway between it and the window's edge; in the dark theme the pill is tinted with the accent
- The vehicle list in the sidebar fades out above the account card, and under the wordmark once it is scrolled

## [1.4.0] - 2026-12-09

### Added
- The app has a new icon, shown in the browser tab, the sidebar, the sign-in page and exported PDFs. Adding Garage Logbook to an iPhone or iPad home screen now uses it too

## [1.3.0] - 2026-11-23

### Added
- An optional Cloudflare Turnstile check on the sign-in page, set up by an admin in Settings, Sign-in protection. It turns on only after a test check with the keys passes
- Back up a whole install and restore it on another, from Settings, Backup and restore (admins only). A backup is one zip with every user, vehicle, record, reminder and setting, plus all photos and receipts. Restoring replaces everything and signs everyone out. The backup uploads in pieces of up to 90 MB, so a restore works behind a proxy that limits uploads, such as Cloudflare
- Service reminders can have an estimated cost. It shows with the reminder on the vehicle's page and under Coming up on the dashboard, which adds up the estimates for what is overdue or due soon

## [1.2.0] - 2026-11-23

### Added
- Photos can be HEIC, the format iPhones take them in, on records and vehicles. They are saved as JPEG, so every browser and the PDF export can show them
- Add links to a service record or a reminder, such as where to buy a part, a diagram, the manual or a how-to video. A record's links show when viewing it, in its PDF and in the CSV export, and search finds records by them; a reminder's show under it on the vehicle's page
- Service reminders are added and edited in the panel that slides in from the right, like records and vehicles

### Changed
- The cost on a service record is now either a single amount or itemized into parts, labor, shipping and tax, chosen with a switch above it. Labor, shipping and tax no longer need a part listed to count
- The record form puts the service date, odometer and vendor on one row, and drops the hints under parts and labor and inside notes

### Fixed
- Photo pickers offering image formats that were not saved. They now offer the ones that are, listed under Photos on a record

## [1.1.0] - 2026-11-22

### Added
- List the parts that went into a record, each with its vendor and cost, and add what the labor came to, plus shipping and tax. With parts or labor entered, the record's cost adds itself up. They show when viewing the record, in its PDF and in the CSV export, and search finds records by part

### Fixed
- Exported PDFs taking a long time to show their first page in some viewers
- The total row of a PDF's records table repeating at the foot of every page, and a record's heading in a PDF being split from its details at a page break

## [1.0.1] - 2026-11-22

### Fixed
- The gap under the figures beside a vehicle's photo: they now reach the photo's bottom edge, and switch to two rows when the window is too narrow for four

## [1.0.0] - 2026-11-22

### Added
- A redesigned dashboard with spending over the last 12 months, spending by type, the reminders coming up next, recent service and every vehicle at a glance
- A top bar on every page with its title, search and main action; the dashboard's time range is picked there instead of in Settings
- Service records open in a panel that slides in from the right, and Edit turns the same panel into the record's form. Records and vehicles are added there too, and records can be logged from the dashboard by choosing the vehicle
- Export a vehicle's whole service history as one PDF from its menu, with totals, a table of every record, and each record's notes, photos and receipts, which are attached to the file
- Tick records on a vehicle's page, or the box at the top of the list to select them all, and export each as its own PDF. Several arrive together in one zip file; an open record can also be exported on its own
- The theme can follow the system setting, and a theme button sits in the sidebar footer
- Each page and each open record has its own address, so reloading or bookmarking keeps your place

### Changed
- Duplicating a record opens the copy, ready to change
- The Export CSV permission is now called Export records and covers PDF export as well
- Settings opens as a two-pane window with its sections down the side; on phones it opens as a list
- The sidebar lists vehicles with their photos and marks the current page with a bar; the version moved to Settings and About
- The interface uses Inter throughout and fills the width of the window
- Redesigned About section with the tools Garage Logbook is built with

## [0.4.0] - 2026-11-15

### Added
- Saved vendors. The Vendor field on a service record lists them as you type, and a vendor not on the list can be added from the field without leaving the record
- A Vendors tab in Settings to add, rename and remove saved vendors
- An IMAGE_TAG setting picks the release channel: stable (the default), beta, or a fixed version

### Changed
- Vendors already used on your records are added to the list on the first start after updating. Spellings that differ only in capitals, spacing or punctuation become one vendor

## [0.3.2] - 2026-08-26

### Added
- Service reminders can count down time instead of mileage. A toggle picks which, so "brake fluid every 24 months" works alongside "oil every 5,000 miles"

### Changed
- Time reminders anchor to the date of the last matching service record, the same way mileage ones anchor to its odometer
- Adding a service record now lists that vehicle's counters so you can tick which ones to restart from its mileage or date
- Upcoming Service now sorts mileage and time reminders together by how much of the interval is left

## [0.3.1] - 2026-08-24

### Changed
- Vehicles now appear in the sidebar under My Garage, so you can jump straight to one
- Vehicle cards show upcoming service reminders with their mileage countdown

### Fixed
- Form fields overflowing and being cut off on the right in modals

## [0.3.0] - 2026-08-24

### Added
- Mileage-based service reminders. Set a service interval like "every 30,000 miles" and see what is due

### Changed
- Reminders anchor to your service records, so logging the work rolls the next due mileage forward automatically
- Dashboard now shows a Service Due count and an Upcoming Service list across all vehicles
- Change Password moved into Settings under a new Account tab, with a confirmation field
- Sidebar footer simplified: settings is now a gear icon beside sign out

### Fixed
- A crash on first launch when running with multiple workers

## [0.2.2] - 2026-08-24

### Changed
- Repaired maintenance record attachments link broken by an older database migration
- A failed save no longer locks the database for subsequent saves
- Database migration problems are now logged instead of silently ignored

### Fixed
- Error when saving service records on installs upgraded from earlier versions

## [0.2.1] - 2026-07-04

### Changed
- Rebranded from viibeware Corp. to Hyprlab
- New Hyprlab logo; branding links now point to hyprlab.co
- Project moved to github.com/hyprlab and Docker Hub hyprlab/garage-logbook

## [0.2.0] - 2026-06-18

### Changed
- Now open source under the GNU Affero General Public License v3.0

## [0.1.13] - 2026-04-13

### Changed
- Settings link in sidebar footer restyled as a centered, bordered button

## [0.1.12] - 2026-04-11

### Changed
- New app logo and favicon
- Added About section with changelog and support contact

## [0.1.11] - 2026-04-08

### Changed
- Dark/light theme toggle switch replaces dropdown
- Settings modal fixed height to prevent layout shifting between tabs
- Settings button styled consistently with sidebar nav items

## [0.1.10] - 2026-04-07

### Fixed
- Database migration for multi-user support on existing installs

## [0.1.9] - 2026-04-07

### Changed
- Multi-user support with per-user data isolation
- Admins can view all users' vehicles and records with owner labels
- Granular permission toggles for editor role
- Removed viewer role in favor of configurable editor permissions
- Light and dark theme support
- Settings moved to a modal with blur backdrop
- Add Vehicle button moved into My Garage view

## [0.1.8] - 2026-04-05

### Changed
- PDF document upload support for maintenance records (receipts, invoices)
- Documents display as download links in record detail view
- Error handlers for 413 and 500 responses return JSON for API routes
- Resilient JS error handling for non-JSON server responses
- Gunicorn error logging and extended timeout

## [0.1.7] - 2026-04-05

### Changed
- Environment configuration via .env file
- Configurable port via APP_PORT variable
- Added .env.example template

## [0.1.6] - 2026-04-05

### Changed
- Renamed project from car-maintenance-tracker to garage-logbook
- New GL logo and favicon
- First-login password change prompt for default admin account
- Import CSV and Users moved from sidebar into Settings tabs
- Import button added to car detail view header
- Export button renamed to "Export All Records"
- Hyprlab branding links to hyprlab.co

## [0.1.5]

### Changed
- Docker Compose packaging with named volume for persistent data
- Environment-configurable SECRET_KEY, DATABASE_PATH, and UPLOAD_FOLDER
- Upload serving route for Docker volume compatibility
- Database initialization runs at module level for gunicorn compatibility

## [0.1.4]

### Changed
- Inspection maintenance type added
- Record duplication feature
- "Parts Vendor" renamed to "Vendor"

## [0.1.3]

### Changed
- Authentication system with login/logout
- Role-based access control (admin, editor, viewer)
- Hyprlab branding
- Base font size set to 1.2rem

## [0.1.2]

### Changed
- AJAX-powered search across vehicles and maintenance records
- Sort options for maintenance records
- CSV export for maintenance records

## [0.1.1]

### Changed
- Maintenance record image gallery with lightbox viewer
- Dashboard with stats cards and recent activity
- Per-user settings for dashboard customization

## [0.1.0]

### Changed
- Initial release
- Vehicle management (add, edit, delete with photo upload)
- Maintenance record tracking with cost, mileage, vendor, and notes
- Dark theme UI with DM Sans typography
- SQLite database with WAL mode
- Mobile responsive layout
