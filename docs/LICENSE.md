# License

Garage Logbook is free software, licensed under the GNU Affero General Public
License v3.0 or later ([AGPL-3.0-or-later](../LICENSE)). You may run, study,
share and modify it. If you run a modified version as a service other people
use over a network, the AGPL requires you to offer them its source code.

## Third-party notices

The Docker image includes the following work by others, under their own
licenses.

| Work | Used for | License |
| --- | --- | --- |
| [Inter](https://rsms.me/inter/) | The interface and PDF typeface | SIL Open Font License 1.1 ([`static/fonts/OFL.txt`](../static/fonts/OFL.txt)) |
| [Flask](https://flask.palletsprojects.com/) | The web framework | BSD-3-Clause |
| [Gunicorn](https://gunicorn.org/) | The web server | MIT |
| [WeasyPrint](https://weasyprint.org/) | Rendering the PDF export | BSD-3-Clause |
| [Babel](https://babel.pocoo.org/) | Currency names and formats, from the Unicode CLDR | BSD-3-Clause; CLDR data under the Unicode License |
| [Pillow](https://python-pillow.github.io/) | Saving HEIC photos as JPEG | MIT-CMU |
| [pillow-heif](https://github.com/bigcat88/pillow_heif) | Reading HEIC photos | BSD-3-Clause; its binary wheels are GPL-2.0, as they bundle libheif and libde265 (LGPL-3.0) and x265 (GPL-2.0) |
| [Python](https://www.python.org/) and [Debian](https://www.debian.org/) | The image's base, including SQLite and Pango | Their own licenses, listed in the image |

These packages bring others of their own, such as fontTools and tinycss2. The
full license texts come with each package inside the image.
