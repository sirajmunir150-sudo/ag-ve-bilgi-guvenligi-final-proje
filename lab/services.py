#!/usr/bin/env python3
"""Laboratuvar düğümlerindeki örnek TCP servisleri (SSH, HTTP, PostgreSQL, metrics taklidi).

Her bağlantıya tek satırlık bir kimlik mesajı gönderir. İstemci "STREAM" yazarsa
0.2 sn'de bir sayaç yollar; açık oturumun iptal anında kesildiğini ölçmek için.
"""
import socket
import sys
import threading
import time

BANNERS = {
    22: "SSH-2.0-OpenSSH_10.0",
    80: "HTTP/1.1 200 OK",
    443: "HTTPS 200 OK",
    5432: "PostgreSQL 17 hazir",
    9100: "node_exporter metrics",
}


def handle(conn: socket.socket, name: str, port: int) -> None:
    with conn:
        try:
            conn.sendall(f"GECIT {name}:{port} {BANNERS.get(port, '')}\n".encode())
            conn.settimeout(20)
            if conn.recv(64).startswith(b"STREAM"):
                tick = 0
                while True:
                    tick += 1
                    conn.sendall(f"tick {tick}\n".encode())
                    time.sleep(0.2)
        except OSError:
            pass


def serve(name: str, port: int) -> None:
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))
    sock.listen(64)
    while True:
        conn, _ = sock.accept()
        threading.Thread(target=handle, args=(conn, name, port), daemon=True).start()


if __name__ == "__main__":
    node, ports = sys.argv[1], [int(p) for p in sys.argv[2].split(",")]
    for p in ports:
        threading.Thread(target=serve, args=(node, p), daemon=True).start()
    print(f"{node} servisleri hazır: {ports}", flush=True)
    while True:
        time.sleep(3600)
