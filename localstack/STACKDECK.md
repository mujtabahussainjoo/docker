# StackDeck — AWS-style console for LocalStack

A browser UI for browsing and managing AWS resources running in the LocalStack
container on this machine. Built on AWS's own open-source **Cloudscape** design
system, so it looks like the real AWS Management Console.

**URL: http://localhost:4577**

---

## Why this exists

LocalStack used to ship a web dashboard on port 4510. It was deprecated and
then **fully removed from the Docker image**. Port 4510 is still published by
our compose file, but nothing listens inside the container, so it returns
connection-refused. That port range is only the legacy external-service range —
it is not a UI.

Port 4566 is the raw AWS API edge. It replies `Content-Length: 0` and will
always render as a blank white page in a browser. The only browser-useful 4566
URL is `http://localhost:4566/_localstack/health`.

The official replacement (LocalStack's Resource Browser) is a paid feature and
requires an auth token, which this setup deliberately avoids — see
[Why not the official UI](#why-not-the-official-ui).

---

## What's running

| | |
|---|---|
| Container | `stackdeck` |
| Image | `ghcr.io/liammizrahi/stackdeck:latest` |
| Image size | 335 MB (80 MB compressed) |
| Image built | 2026-07-02 |
| Port | `4577` (host) → `4577` (container) |
| Restart policy | none (set one if you want it) |
| Upstream | https://github.com/liammizrahi/stackdeck (MIT) |

Configured in [`docker-compose.yml`](docker-compose.yml):

```yaml
stackdeck:
  container_name: stackdeck
  image: ghcr.io/liammizrahi/stackdeck:latest
  ports:
    - "4577:4577"
  environment:
    - AWS_ENDPOINT_URL=http://localstack:4566
    - AWS_REGION=us-east-1
    - AWS_ACCESS_KEY_ID=test
    - AWS_SECRET_ACCESS_KEY=test
  depends_on:
    - localstack
```

`AWS_ENDPOINT_URL` uses the **compose service name** `localstack`, not
`localhost`. Inside a container, `localhost` refers to the container itself, so
pointing it there would fail.

---

## Start / stop

```bash
docker compose up -d stackdeck     # start
docker compose logs -f stackdeck   # watch logs
docker compose stop stackdeck      # pause
docker compose up -d               # start everything (localstack + stackdeck)
docker compose down                # stop all
```

## Access

| From | URL |
|---|---|
| Same machine | http://localhost:4577 |
| Another device on the LAN | http://172.27.97.72:4577 |
| Over SSH | `ssh -L 4577:localhost:4577 user@server` then open localhost:4577 |

---

## Supported services

StackDeck ships **38 service pages**, discovered at
`/app/apps/web/app/services` inside the container:

```
acm apigateway appconfig appsync athena backup cloudformation cloudfront
cloudtrail cloudwatch cognito dynamodb ec2 ecr ecs efs elasticache elbv2
eventbridge firehose glue iam kinesis kms lambda opensearch organizations
rds route53 s3 scheduler secretsmanager ses sns sqs ssm stepfunctions vpc
```

### Important: a route existing does not mean it works

This is LocalStack **Community Edition 3.8.1**, which emulates **35 services**.
16 StackDeck pages have no backend behind them and will show empty:

```
appconfig  appsync  athena    backup    cloudfront  cloudtrail
cognito    ecr      ecs      efs       elasticache elbv2
glue       organizations  rds  vpc
```

Do not conclude StackDeck is broken when these are blank — the LocalStack
container simply does not implement those APIs.

`eventbridge` and `opensearch` are **naming differences, not gaps** — LocalStack
exposes the same APIs as `events` and `es`/`opensearch`.

To see what is actually live at any time:

```bash
curl -s http://localhost:4566/_localstack/health | python3 -m json.tool
```

---

## Verify it is working

**1. Server responds**
```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:4577/     # 200
```

**2. Real data reaches it** (not just an empty shell)
```bash
curl -s http://localhost:4577/services/s3 | grep -o demo-bucket
curl -s http://localhost:4577/services/dynamodb | grep -o demo-table
```

**3. Prove it is live, not cached** — create something and watch it appear:
```bash
cd localstack && source .venv/bin/activate
awslocal s3 mb s3://live-proof-test
sleep 6
curl -s http://localhost:4577/services/s3 | grep -o live-proof-test   # should appear
awslocal s3 rb s3://live-proof-test
```

If the new bucket shows up, the whole chain works: browser → StackDeck →
LocalStack → live data.

---

## Troubleshooting

**Page loads but every service is empty**
`AWS_ENDPOINT_URL` is wrong. It must be `http://localstack:4566` (service name)
when running in this compose network. Check:
```bash
docker inspect stackdeck --format '{{range .Config.Env}}{{println .}}{{end}}' | grep AWS_ENDPOINT
docker exec stackdeck wget -qO- http://localstack:4566/_localstack/health | head -c 100
```

**Port 4577 already in use**
```bash
ss -tln | grep 4577
```
Change the host side in `docker-compose.yml` to something free.

**`localhost:4577` blank in browser**
Use `http://172.27.97.72:4577` instead, or forward the port over SSH. If you are
on a different machine than the server, `localhost` points at *your* machine.

**Container restarts / data disappears**
Expected. LocalStack runs with `PERSISTENCE=0`, so all resources are lost on
`docker compose down`. Set `PERSISTENCE=1` in a `.env` file to keep state.

---

## Why not the official UI

LocalStack's own Resource Browser is a paid feature requiring
`LOCALSTACK_AUTH_TOKEN` from https://app.localstack.cloud.

From LocalStack's docs: *"Starting on March 23, 2026, LocalStack for AWS will
consolidate into a single image that requires authentication."* That is why
this project pins `localstack/localstack:3.8.1` — the last release that runs
fully offline with no account. Adding a token would undo that.

## Alternatives evaluated

| Project | Stars | Verdict |
|---|---|---|
| **`liammizrahi/stackdeck`** | 33 | **Chosen.** MIT, active, prebuilt multi-arch image, uses Cloudscape. |
| `fgiova/localstack-explorer` | 7 | Viable runner-up. Fewer services, plainer UI. On Docker Hub (1.7k pulls). |
| `dantasrafael/localstack-web` | 192 | Most stars, but last pushed Jun 2025 — stale. |
| `atu1koshta/localstack-dashboard` | 0 | Unproven personal project. |
| `otaviosoaresp/localstack-webui` | 0 | Unproven personal project. |
| `zoca-ai/localstack-ui` | 0 | Unproven, last pushed Jul 2025. |

Star counts verified via the GitHub API on 2026-09-29.

---

## Removing it

Purely additive — removing StackDeck does not affect LocalStack or anything else:

```bash
docker compose stop stackdeck
# or remove the service from docker-compose.yml, then:
docker compose up -d
```

The image stays cached; `docker image rm ghcr.io/liammizrahi/stackdeck:latest`
deletes it from disk.

---

## Related

- [`README.md`](README.md) — the full LocalStack setup, CLI usage, AWS service list
- `dashboard.py` — a ~40-line read-only fallback dashboard on port 8090
