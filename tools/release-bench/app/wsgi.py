BIG = b"x" * 65536


def application(environ, start_response):
    if environ["PATH_INFO"] == "/big":
        start_response("200 OK", [("Content-Type", "text/plain"),
                                  ("Content-Length", str(16 * len(BIG)))])
        return [BIG] * 16
    n = 0
    if environ["REQUEST_METHOD"] == "POST":
        while True:
            block = environ["wsgi.input"].read(65536)
            if not block:
                break
            n += len(block)
    body = b"hello %8d\n" % n
    start_response("200 OK", [("Content-Type", "text/plain"),
                              ("Content-Length", str(len(body)))])
    return [body]
