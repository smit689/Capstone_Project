import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class TrafficHandler(BaseHTTPRequestHandler):
    mode = "healthy"

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/healthz":
            status, body = 200, {"status": "alive"}
        elif path == "/traffic":
            if self.mode == "broken":
                status, body = 500, {"error": "simulated demo outage"}
            else:
                status, body = 200, {"segment": "demo-road", "speed_kmh": 42}
        else:
            status, body = 404, {"error": "not found"}

        content = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    mode = os.environ.get("TRAFFIC_API_MODE", "healthy")
    if mode not in {"healthy", "broken"}:
        raise ValueError("TRAFFIC_API_MODE must be healthy or broken")
    TrafficHandler.mode = mode
    host = os.environ.get("TRAFFIC_API_HOST", "127.0.0.1")
    port = int(os.environ.get("TRAFFIC_API_PORT", "8000"))
    with ThreadingHTTPServer((host, port), TrafficHandler) as server:
        print(f"Demo traffic API listening on {host}:{port} ({mode})", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()