"""The key that signs the session cookies: SECRET_KEY from the environment,
otherwise a generated one kept beside the database."""

import os
import secrets

from .db import data_dir, startup_lock

KEY_FILE = ".secret_key"

# Every key the repository has ever published, in the code, the image, the
# compose file or the docs. Whoever knows the key can sign themselves in as
# any user, so an install still set to one of these gets its own instead.
PUBLISHED_KEYS = {
    "change-this-to-a-random-secret-key-in-production",
    "change-me-in-docker-compose",
    "CHANGE-ME-replace-with-a-random-string",
    "CHANGE-ME-generate-a-random-string",
    "your-generated-key-here",
    "replace-with-a-long-random-string",
    "10020198c11512cbf77c28b9152e1ffe649e4c75c776d61558562c02533a1390",
}


def secret_key(logger):
    key = os.environ.get("SECRET_KEY", "")
    if key.strip() in PUBLISHED_KEYS:
        logger.warning(
            "SECRET_KEY is a placeholder anyone can look up, so it is ignored and a generated key is used."
            " Empty it in .env, or set your own."
        )
    elif key.strip():
        return key
    return generated_key()


def generated_key():
    """The install's own key, made at the first start. The lock is there
    because every worker asks at once, and all must sign with the same one."""
    path = os.path.join(data_dir(), KEY_FILE)
    with startup_lock():
        if os.path.exists(path):
            with open(path) as f:
                key = f.read().strip()
            if key:
                return key
        key = secrets.token_hex(32)
        write_private(path, key)
        return key


def write_private(path, text):
    """Whole or not at all, and never readable by another user."""
    tmp = path + ".tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
