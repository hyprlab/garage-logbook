"""Small helpers for answering a request."""

from flask import Response, abort, jsonify, make_response


def fail(message, status=400, **extra):
    """End the request with a JSON error: {"error": message, ...extra}."""
    abort(make_response(jsonify({"error": message, **extra}), status))


def download(body, mimetype, fname):
    return Response(
        body, mimetype=mimetype, headers={"Content-Disposition": f'attachment; filename="{fname}"'}
    )
