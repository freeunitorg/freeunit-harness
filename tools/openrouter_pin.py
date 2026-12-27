"""One OpenRouter host for one dsh run, with the price that OpenRouter bills. Used by dsh-review.

Several hosts sell the same open model on OpenRouter, at different prices and with
separate caches, and OpenRouter changes between them. dsh has no setting for the
host. So dsh talks to this forwarder on 127.0.0.1, which adds the host to each
request ("provider": {"only": [...], "allow_fallbacks": false}), adds the login, so
the model's box never has it, and adds up `usage.cost` of the answers. It refuses
new requests at the cap. The path has a random part: another user of the machine
cannot spend through it.
"""
import http.server
import json
import secrets
import threading
import urllib.error
import urllib.request

URL = "https://openrouter.ai/api/v1/chat/completions"


class Pin:
    def __init__(self, host, key, cap, url=URL):
        self.host, self.key, self.cap, self.url = host, key, cap, url
        self.cost = 0.0
        self.unknown = False           # an answer came without its price
        self.providers = set()         # who answered
        self.lock = threading.Lock()
        path = f"/{secrets.token_urlsafe(16)}"
        pin = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                if self.path != path + "/chat/completions":
                    return self.send_error(404)
                size = int(self.headers.get("Content-Length", 0))
                pin.forward(self, json.loads(self.rfile.read(size)))

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self.server.server_port}{path}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def forward(self, client, body):
        if self.unknown or self.cost >= self.cap:
            return client.send_error(402, "cost limit of dsh-review")
        body.update(provider={"only": [self.host], "allow_fallbacks": False},
                    stream=True, usage={"include": True})
        request = urllib.request.Request(
            self.url, json.dumps(body).encode(),
            {"Content-Type": "application/json",
             "Authorization": f"Bearer {self.key}"})
        try:
            answer = urllib.request.urlopen(request, timeout=300)
        except urllib.error.HTTPError as e:
            return self.reply(client, e.code, "application/json", [e.read()])
        except OSError as e:
            return client.send_error(502, type(e).__name__)
        with answer:
            self.reply(client, 200, "text/event-stream", self.booked(answer))

    def booked(self, lines):
        """The lines of an answer; its price counts before dsh sees the end."""
        cost = None
        try:
            for line in lines:
                if line.startswith(b"data: {"):
                    event = json.loads(line[6:])
                    if event.get("provider"):
                        self.providers.add(event["provider"])
                    seen = (event.get("usage") or {}).get("cost")
                    if seen is not None and cost is None:
                        cost = seen
                        with self.lock:
                            self.cost += cost
                yield line
        finally:
            if cost is None:
                self.unknown = True

    @staticmethod
    def reply(client, status, kind, lines):
        client.send_response(status)
        client.send_header("Content-Type", kind)
        client.end_headers()
        gone = False
        for line in lines:             # to the end: the price comes last
            if not gone:
                try:
                    client.wfile.write(line)
                    client.wfile.flush()
                except OSError:
                    gone = True
