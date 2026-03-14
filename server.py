#!/usr/bin/env python3
"""
Token Monitoring Dashboard - Proxy Server
Anthropic API 호출을 프록시하여 CORS 문제를 해결합니다.
"""

import http.server
import json
import urllib.request
import urllib.error
import os
import sys
from urllib.parse import urlparse, parse_qs

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
ANTHROPIC_BASE = "https://api.anthropic.com"


class ProxyHandler(http.server.SimpleHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/"):
            self._proxy_request("GET")
        else:
            super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            self._proxy_request("POST")
        else:
            self.send_error(404)

    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, x-api-key, anthropic-version, anthropic-beta")

    def _proxy_request(self, method):
        # /api/v1/... -> https://api.anthropic.com/v1/...
        target_path = self.path[4:]  # remove "/api"
        target_url = ANTHROPIC_BASE + target_path

        # Read request body for POST
        body = None
        if method == "POST":
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length > 0:
                body = self.rfile.read(content_length)

        # Build proxy request
        req = urllib.request.Request(target_url, data=body, method=method)

        # Forward relevant headers
        for header in ["x-api-key", "anthropic-version", "anthropic-beta", "content-type"]:
            value = self.headers.get(header)
            if value:
                req.add_header(header, value)

        if "content-type" not in {h.lower() for h in req.headers}:
            req.add_header("Content-Type", "application/json")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                resp_body = resp.read()
                self.send_response(resp.status)
                self._set_cors_headers()
                self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                self.end_headers()
                self.wfile.write(resp_body)
        except urllib.error.HTTPError as e:
            resp_body = e.read()
            self.send_response(e.code)
            self._set_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(resp_body)
        except Exception as e:
            self.send_response(502)
            self._set_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    server = http.server.HTTPServer(("0.0.0.0", PORT), ProxyHandler)
    print(f"Token Monitor Dashboard running at http://localhost:{PORT}")
    print(f"Proxying Anthropic API at /api/ -> {ANTHROPIC_BASE}/")
    print("Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()
