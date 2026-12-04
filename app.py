import html
import json
import os
import socket
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PORT = int(os.getenv("PORT", "3000"))
DATA_DIR = Path(os.getenv("DATA_DIR", "/tmp/kube-demo-data"))


def get_app_info():
    return {
        "title": os.getenv("APP_TITLE", "Kubernetes Demo App"),
        "message": os.getenv("APP_MESSAGE", "Configuration loaded from defaults"),
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "supportEmail": os.getenv("SUPPORT_EMAIL", "not-configured"),
        "podName": os.getenv("POD_NAME", socket.gethostname()),
        "namespace": os.getenv("POD_NAMESPACE", "local"),
    }


def record_visit(info, data_dir=None):
    target_dir = Path(data_dir) if data_dir else DATA_DIR
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        log_file = target_dir / "visits.log"
        timestamp = datetime.now(timezone.utc).isoformat()
        with log_file.open("a", encoding="utf-8") as stream:
            stream.write(f"{timestamp} {info['podName']}\n")
        with log_file.open(encoding="utf-8") as stream:
            return sum(1 for line in stream if line.strip())
    except OSError as error:
        print(f"Unable to use persistent storage: {error}", flush=True)
        return "unavailable"


def render_page(info, visits):
    cards = "".join(
        f"<article><span>{html.escape(label)}</span>"
        f"<strong>{html.escape(str(value))}</strong></article>"
        for label, value in (
            ("Version", info["version"]),
            ("Pod", info["podName"]),
            ("Namespace", info["namespace"]),
            ("PVC visits", visits),
        )
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(info['title'])}</title>
  <style>
    :root {{ color-scheme:light; --ink:#17211b; --green:#146b4a; --line:#b8b1a2; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; min-height:100vh; display:grid; place-items:center; color:var(--ink); background:radial-gradient(circle at 15% 20%,#d4edba 0,transparent 30%),linear-gradient(135deg,#f8f3e7,#e8e0cf); font-family:Georgia,"Times New Roman",serif; }}
    main {{ width:min(960px,92vw); padding:clamp(2rem,7vw,5rem); border:1px solid var(--line); background:rgba(255,255,255,.62); box-shadow:14px 14px 0 var(--green); }}
    .eyebrow {{ font:700 .75rem/1.2 ui-monospace,monospace; letter-spacing:.18em; text-transform:uppercase; color:var(--green); }}
    h1 {{ margin:.5rem 0 1rem; max-width:720px; font-size:clamp(3rem,8vw,6.5rem); line-height:.86; letter-spacing:-.055em; }}
    .message {{ max-width:620px; font-size:1.2rem; line-height:1.6; }}
    section {{ display:grid; grid-template-columns:repeat(4,1fr); margin:3rem 0 2rem; border-top:1px solid var(--line); border-left:1px solid var(--line); }}
    article {{ min-width:0; padding:1rem; border-right:1px solid var(--line); border-bottom:1px solid var(--line); }}
    article span {{ display:block; margin-bottom:.6rem; font:700 .68rem ui-monospace,monospace; text-transform:uppercase; letter-spacing:.12em; }}
    article strong {{ display:block; overflow-wrap:anywhere; font-size:1rem; color:var(--green); }}
    footer {{ font:600 .8rem/1.5 ui-monospace,monospace; }}
    @media (max-width:700px) {{ main {{ padding:2rem; box-shadow:8px 8px 0 var(--green); }} section {{ grid-template-columns:1fr 1fr; }} }}
  </style>
</head>
<body><main>
  <div class="eyebrow">Live from Kubernetes · Python</div>
  <h1>{html.escape(info['title'])}</h1>
  <p class="message">{html.escape(info['message'])}</p>
  <section>{cards}</section>
  <footer>Support: {html.escape(info['supportEmail'])} · Refresh to see requests reach different replicas.</footer>
</main></body></html>"""


class AppHandler(BaseHTTPRequestHandler):
    def send_content(self, status, content_type, body):
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        route = self.path.split("?", maxsplit=1)[0]
        if route == "/healthz":
            self.send_content(200, "application/json", json.dumps({"status": "ok"}))
            return
        if route == "/api/info":
            self.send_content(200, "application/json", json.dumps(get_app_info()))
            return
        if route == "/":
            info = get_app_info()
            self.send_content(
                200,
                "text/html; charset=utf-8",
                render_page(info, record_visit(info)),
            )
            return
        self.send_content(404, "application/json", json.dumps({"error": "Not found"}))

    def log_message(self, message_format, *args):
        print(f"{self.address_string()} - {message_format % args}", flush=True)


def create_server(host="0.0.0.0", port=PORT):
    return ThreadingHTTPServer((host, port), AppHandler)


if __name__ == "__main__":
    server = create_server()
    print(f"Python Kubernetes demo app listening on port {PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

