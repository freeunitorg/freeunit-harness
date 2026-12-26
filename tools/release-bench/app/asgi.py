BIG = b"x" * 65536


async def application(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            m = await receive()
            await send({"type": m["type"] + ".complete"})
            if m["type"] == "lifespan.shutdown":
                return
    if scope["type"] == "websocket":
        await receive()
        await send({"type": "websocket.accept"})
        while True:
            m = await receive()
            if m["type"] == "websocket.disconnect":
                return
            kind = "bytes" if m.get("text") is None else "text"
            await send({"type": "websocket.send", kind: m[kind]})
    parts = [BIG] * 16 if scope["path"] == "/abig" else [b"hello world\n"]
    size = str(sum(map(len, parts))).encode()
    await send({"type": "http.response.start", "status": 200,
                "headers": [(b"content-type", b"text/plain"), (b"content-length", size)]})
    for i, part in enumerate(parts):
        await send({"type": "http.response.body", "body": part, "more_body": i + 1 < len(parts)})
