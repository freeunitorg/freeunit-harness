"""ws.py PORT KIND ROUNDS -- WebSocket echo client for host.py.

One connection, a block of messages in flight. KIND: small (32 text messages of
100 bytes), frag (the same in two fragments), big (2 binary messages of 60000).
"""
import socket
import struct
import sys

MASK = b"abcd"


def frame(op, data, fin=1):
    n = len(data)
    if n < 126:
        size = bytes([128 | n])
    elif n < 65536:
        size = bytes([254]) + struct.pack(">H", n)
    else:
        size = bytes([255]) + struct.pack(">Q", n)
    key = (MASK * (n // 4 + 1))[:n]
    masked = int.from_bytes(data, "big") ^ int.from_bytes(key, "big")
    return bytes([(fin << 7) | op]) + size + MASK + masked.to_bytes(n, "big")


def main():
    port, kind, rounds = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    # one message, messages per block, bytes of one echoed frame
    one, per, reply = {
        "small": (frame(1, b"t" * 100), 32, 102),
        "frag": (frame(1, b"t" * 50, 0) + frame(0, b"u" * 50), 32, 102),
        "big": (frame(2, b"b" * 60000), 2, 60004),
    }[kind]
    s = socket.create_connection(("127.0.0.1", port), timeout=30)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    s.sendall(b"GET /ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\n"
              b"Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
              b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n")
    head = b""
    while b"\r\n\r\n" not in head:
        got = s.recv(4096)
        if not got:
            sys.exit("ws.py: closed during the handshake")
        head += got
    if b" 101 " not in head:
        sys.exit("ws.py: no 101: %r" % head[:200])
    block, want = one * per, reply * per
    for _ in range(rounds):
        s.sendall(block)
        n = 0
        while n < want:
            got = len(s.recv(1 << 20))
            if not got:
                sys.exit("ws.py: closed after %d of %d bytes" % (n, want))
            n += got
        if n != want:
            sys.exit("ws.py: %d bytes, expected %d" % (n, want))
    s.sendall(frame(8, b"\x03\xe8"))
    s.recv(100)


main()
