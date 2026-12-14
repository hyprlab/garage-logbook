"""Small helpers for answering a request."""

from flask import Response, abort, jsonify, make_response, request


def fail(message, status=400, **extra):
    """End the request with a JSON error: {"error": message, ...extra}."""
    abort(make_response(jsonify({"error": message, **extra}), status))


def json_body():
    """The request's JSON object, {} without one. A body that is JSON but not
    an object ends the request."""
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        fail("The request body must be a JSON object.")
    return data


def text(data, key, default=""):
    """data[key] as text, default when it is missing or null; anything but
    text ends the request."""
    value = data.get(key)
    if value is None:
        return default
    if not isinstance(value, str):
        fail(f"{key} must be text.")
    return value


def download(body, mimetype, fname):
    return Response(
        body, mimetype=mimetype, headers={"Content-Disposition": f'attachment; filename="{fname}"'}
    )
