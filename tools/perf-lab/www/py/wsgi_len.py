# py-wsgi-len: a WSGI hello with Content-Length (a known length).
# /__headers returns the HTTP_* request headers as JSON for the lab check.
import json

BODY = b"hello\n"
HEADERS = [("Content-Type", "text/plain"), ("Content-Length", str(len(BODY)))]


def application(environ, start_response):
    if environ.get("PATH_INFO") == "/__headers":
        body = json.dumps({
            key: value
            for key, value in environ.items()
            if key.startswith("HTTP_")
        }).encode("utf-8")
        start_response("200 OK", [
            ("Content-Type", "application/json"),
            ("Content-Length", str(len(body))),
        ])
        return [body]

    start_response("200 OK", HEADERS)
    return [BODY]
