"""Minimal LocalStack dashboard.

LocalStack removed its built-in web UI, and every third-party replacement on
GitHub is an unproven 0-star project. This serves a small self-contained page
from the stdlib plus boto3 (already a dependency of smoke_test.py).

    .venv/bin/python dashboard.py
    # open http://localhost:4510
"""

import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import boto3
from botocore.config import Config

EDGE = "http://localhost:4566"
# NOTE: 4510-4559 are already published by the LocalStack container, so binding
# 4510 here fails with EADDRINUSE even though nothing serves them.
PORT = int(os.environ.get("DASHBOARD_PORT", 8090))
CFG = Config(retries={"max_attempts": 2}, s3={"addressing_style": "path"})
LOCK = threading.Lock()


def client(name):
    return boto3.client(
        name,
        endpoint_url=EDGE,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=CFG,
    )


def collect():
    """Snapshot of what is currently in LocalStack."""
    data = {}

    try:
        data["health"] = client("sts").get_caller_identity()["Account"]
    except Exception as exc:
        data["error"] = f"cannot reach LocalStack: {exc}"

    for label, name, fn in [
        ("buckets", "s3", lambda c: [b["Name"] for b in c.list_buckets()["Buckets"]]),
        ("tables", "dynamodb", lambda c: c.list_tables()["TableNames"]),
        ("functions", "lambda", lambda c: [f["FunctionName"] for f in c.list_functions()["Functions"]]),
        ("topics", "sns", lambda c: [t["TopicArn"].split(":")[-1] for t in c.list_topics()["Topics"]]),
    ]:
        try:
            data[label] = fn(client(name))
        except Exception as exc:
            data[label] = [f"<error: {exc}>"]

    # SQS needs a list-then-describe round trip
    try:
        urls = client("sqs").list_queues().get("QueueUrls", [])
        data["queues"] = [u.rsplit("/", 1)[-1] for u in urls]
    except Exception as exc:
        data["queues"] = [f"<error: {exc}>"]

    try:
        res = client("cloudwatch")
        logs = res.describe_log_groups()["logGroups"]
        data["log_groups"] = [f"{g['logGroupName']} ({g.get('storedBytes', 0)}B)" for g in logs]
    except Exception as exc:
        data["log_groups"] = [f"<error: {exc}>"]

    return data


PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<title>LocalStack</title>
<style>
 body{font:14px/1.5 ui-monospace,Menlo,Consolas,monospace;margin:0;
      background:#11131a;color:#d7dae0}
 header{padding:14px 20px;background:#181b24;border-bottom:1px solid #262a35;
        display:flex;align-items:baseline;gap:14px}
 h1{font-size:15px;margin:0;color:#f0a04b;letter-spacing:.5px}
 .sub{color:#7c8496;font-size:12px}
 main{padding:20px;display:grid;gap:16px;
      grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}
 section{background:#181b24;border:1px solid #262a35;border-radius:6px;padding:12px 14px}
 h2{font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#7c8496;
    margin:0 0 8px;font-weight:600}
 ul{margin:0;padding-left:16px} li{margin:2px 0;color:#d7dae0;word-break:break-all}
 .empty{color:#5a6270;font-style:italic}
 .n{color:#f0a04b;font-weight:600}
 button{position:fixed;right:16px;bottom:16px;background:#f0a04b;color:#111;
        border:0;padding:8px 16px;border-radius:5px;cursor:pointer;font-weight:700}
 button:hover{background:#ffb45c}
 .err{color:#e05561}
</style></head><body>
<header>
  <h1>LocalStack</h1>
  <span class="sub">endpoint <code>__EDGE__</code> &middot; account __ACCT__</span>
</header>
<main>__BODY__</main>
<button onclick="location.reload()">Refresh</button>
<script>setTimeout(()=>location.reload(),10000)</script>
</body></html>"""


def render():
    d = collect()
    blocks = []
    for label, title in [
        ("buckets", "S3 buckets"),
        ("tables", "DynamoDB tables"),
        ("queues", "SQS queues"),
        ("functions", "Lambda functions"),
        ("topics", "SNS topics"),
        ("log_groups", "CloudWatch log groups"),
    ]:
        items = d.get(label) or []
        if items and not str(items[0]).startswith("<error"):
            li = "".join(f"<li>{str(i).replace('&', '&amp;').replace('<', '&lt;')}</li>" for i in items)
            body = f'<ul>{li}</ul>'
        elif items:
            body = f'<ul class="err"><li>{str(items[0])}</li></ul>'
        else:
            body = '<p class="empty">none</p>'
        blocks.append(f"<section><h2>{title} <span class='n'>({len(items)})</span></h2>{body}</section>")

    if "error" in d:
        blocks.insert(
            0,
            "<section><h2>Status</h2>"
            f"<p class='err'>{d['error']}</p></section>",
        )
    return PAGE.replace("__BODY__", "".join(blocks)).replace(
        "__EDGE__", EDGE
    ).replace("__ACCT__", str(d.get("health", "?")))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with LOCK:
            body = render().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    srv = HTTPServer(("0.0.0.0", PORT), Handler)
    print(f"LocalStack dashboard -> http://localhost:{PORT}  (Ctrl+C to stop)")
    if os.environ.get("DASHBOARD_OPEN_BROWSER") == "1":
        try:
            webbrowser.open(f"http://localhost:{PORT}")
        except Exception:
            pass
    srv.serve_forever()
