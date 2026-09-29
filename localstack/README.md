# LocalStack — free AWS sandbox

A local AWS cloud emulator. Every call goes to your machine, so you can build and
break S3, Lambda, DynamoDB, SQS/SNS, API Gateway and more with **zero cost and
zero AWS account**.

- API endpoint: `http://localhost:4566`
- **No web UI** — LocalStack removed its built-in dashboard. See "Web UI" below.
- Image: `localstack/localstack:3.8.1` (Community Edition, no auth token)
- Runs as part of the **root stack** in the parent `docker/` project — the
  `localstack` and `stackdeck` services live in `../docker-compose.yml` on the
  shared `magento` network.

## Start / stop

Run from the **stack root** (`../`, the folder holding `docker-compose.yml`):

```bash
docker compose up -d localstack stackdeck   # start
docker compose logs -f localstack           # watch logs
docker compose stop localstack stackdeck    # stop
docker compose up -d                        # or start the whole stack
```

Wait for it to be ready:

```bash
curl -s http://localhost:4566/_localstack/health | python3 -m json.tool
```

## Use the AWS CLI

`awslocal` is a wrapper that points the CLI at LocalStack automatically:

```bash
source .venv/bin/activate

awslocal s3 mb s3://my-bucket
awslocal s3 cp ./file.txt s3://my-bucket/
awslocal s3 ls

awslocal dynamodb create-table \
  --table-name users \
  --attribute-definitions AttributeName=id,AttributeType=S \
  --key-schema AttributeName=id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST
awslocal dynamodb list-tables

awslocal lambda list-functions
awslocal sqs list-queues
```

Without the venv, the equivalent is plain `aws` plus flags:

```bash
aws --endpoint-url=http://localhost:4566 --region=us-east-1 s3 ls
```

Any credentials work — LocalStack does not validate them. Use `test` / `test`.

## Use boto3

```python
import boto3

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:4566",
    region_name="us-east-1",
    aws_access_key_id="test",
    aws_secret_access_key="test",
)
s3.create_bucket(Bucket="my-bucket")
```

## Verify the whole stack

```bash
.venv/bin/python smoke_test.py
```

Exercises STS, S3, DynamoDB, SNS→SQS fan-out and a real Lambda invoke.

On the very first run the Lambda function can report `Pending` — LocalStack
warms up the runtime after the create call. Re-run the test and it passes.

## Web UI — StackDeck (AWS-console style)

**http://localhost:4577** — this is the one to use for browsing services.

[StackDeck](https://github.com/liammizrahi/stackdeck) (MIT) renders an
AWS-Management-Console-style UI using AWS's own open-source **Cloudscape**
design system. 38 service pages, with create/edit/delete.

```bash
docker compose up -d stackdeck      # from the stack root, already running
```

It reaches LocalStack over the compose network at `http://localstack:4566`
(service name, not `localhost` — inside a container `localhost` is the
container itself).

Per-service pages: `/services/s3`, `/services/sqs`, `/services/dynamodb`,
`/services/lambda`, `/services/sns`, `/services/cloudformation`, …

**16 of those pages have no backend** — this is Community Edition, which
emulates 35 services, so RDS/ECS/VPC/etc. will always look empty. Full details,
verified service list and troubleshooting in **[STACKDECK.md](STACKDECK.md)**.

## No built-in LocalStack UI

LocalStack's old dashboard (port 4510) was deprecated, then fully removed from
the image. Port 4510 is *published* by Docker but nothing listens inside the
container, so it returns connection-refused. The `4510-4559` range in the
compose file is just the legacy external-service range, not a UI.

Port 4566 is the raw AWS API edge — it returns `Content-Length: 0` and will
always look like a blank page in a browser. The only browser-useful 4566 URL is
`/_localstack/health`.

### Older fallback: `dashboard.py`

A ~40-line stdlib+boto3 read-only summary, also included. Useful as a quick
"what exists right now" glance; use StackDeck for actual browsing.

```bash
.venv/bin/python dashboard.py        # http://localhost:8090
```

Port **8090, not 4510** — the compose file already publishes 4510-4559, so
binding 4510 fails with `EADDRINUSE`. Override with `DASHBOARD_PORT=9000`.

## Services available

Check `curl -s http://localhost:4566/_localstack/health`. As of 3.8.1:

APIGateway, ACM, CloudFormation, CloudWatch, DynamoDB, DynamoDB Streams, EC2,
Elasticsearch/OpenSearch, EventBridge (events), Firehose, IAM, Kinesis, KMS,
Lambda, Logs, Redshift, Route53, S3, SecretsManager, SES, SNS, SQS, SSM,
StepFunctions, STS, SWF, Transcribe.

CloudFormation and Step Functions are the highest-value ones for learning —
you can define real infrastructure in YAML and watch it get created.

## Gotchas

**Lambda `PermissionError`** — the most common one. If you build the zip with
Python, `zipfile.writestr` records mode `0600`, and the runtime cannot import
the file. Write entries with `0644` instead:

```python
info = zipfile.ZipInfo("lambda_function.py")
info.external_attr = 0o644 << 16
z.writestr(info, code)
```

**Function stuck in `Pending`** — it takes a few seconds on first deploy. Wait
for `Active`:

```python
lam.get_waiter("function_active_v2").wait(FunctionName="my-fn")
```

**Everything is wiped on restart** — `PERSISTENCE=0`. Set `LOCALSTACK_PERSISTENCE=1`
in the stack root `.env` to keep state across restarts.

**Not a perfect emulator** — LocalStack covers the common APIs, not every edge
case. Treat it as a fast feedback loop, not a substitute for real AWS.

## Switching to the newest LocalStack

Versions 4.x and 2026.x require a free account. If you want them, sign up at
<https://app.localstack.cloud>, grab an auth token, then:

```bash
# add to the stack root .env
echo "LOCALSTACK_AUTH_TOKEN=<your-token>" >> ../.env
sed -i 's|image: localstack/localstack:3.8.1|image: localstack/localstack:latest|' ../docker-compose.yml
docker compose up -d localstack
```

The 3.8.1 pin keeps everything offline and free with no signup, which is why
it's the default here.
