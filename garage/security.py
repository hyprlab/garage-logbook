"""Request guards. Cross-site request forgery: a request that changes
something must come from this app's own pages, which a browser says in the
Sec-Fetch-Site header, or failing that in Origin. A client that is not a
browser sends neither and carries no one else's session cookie, so it passes."""

import hashlib
from urllib.parse import urlsplit

from flask import request

from .web import fail

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
SAME_SITE = {"same-origin", "none"}  # "none": typed in, a bookmark, not another site


def from_another_site():
    """True when a browser says the request came from a page on another site."""
    fetch_site = request.headers.get("Sec-Fetch-Site")
    if fetch_site:
        return fetch_site not in SAME_SITE
    origin = request.headers.get("Origin")
    if not origin:
        return False
    return origin == "null" or urlsplit(origin).netloc != request.host


def refuse_cross_site():
    """Before each request: refuse a change sent from another site's page."""
    if request.method not in SAFE_METHODS and from_another_site():
        fail("This request came from another site and was refused.", 403)


def register(app):
    # Named after the secret key, so each install has its own. Browsers share
    # cookies between the ports of one host: under Flask's default name, any
    # other app at the same address signed this one out when it set its own.
    key = app.config["SECRET_KEY"].encode()
    app.config["SESSION_COOKIE_NAME"] = f"garage_session_{hashlib.blake2b(key, digest_size=4).hexdigest()}"
    # Lax keeps the session cookie off other sites' form posts and fetches,
    # the first line of defense; refuse_cross_site is the second.
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.before_request(refuse_cross_site)
