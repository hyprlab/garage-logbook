# Garage Logbook - self-hosted vehicle maintenance tracker
# Copyright (C) 2026 Hyprlab
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""The entry point: `gunicorn app:app` in the container, `python app.py` to
develop. The server itself is the garage package. The version lives here,
where the release tools set it."""

from garage import create_app

APP_VERSION = "1.10.0-beta.1"

app = create_app(APP_VERSION)

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
