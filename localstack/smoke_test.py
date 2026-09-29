"""Smoke test against the local LocalStack instance.

Run:  .venv/bin/python smoke_test.py
"""

import boto3
from botocore.config import Config

ENDPOINT = "http://localhost:4566"
CFG = Config(retries={"max_attempts": 3}, s3={"addressing_style": "path"})


def client(name):
    return boto3.client(
        name,
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=CFG,
    )


def test_sts():
    ident = client("sts").get_caller_identity()
    print(f"  STS  account ........ {ident['Account']}")


def test_s3():
    s3 = client("s3")
    try:
        s3.create_bucket(Bucket="demo-bucket")
    except s3.exceptions.BucketAlreadyOwnedByYou:
        pass
    s3.put_object(Bucket="demo-bucket", Key="hello.txt", Body=b"hello localstack")
    obj = s3.get_object(Bucket="demo-bucket", Key="hello.txt")
    print(f"  S3   put/get ........ {obj['Body'].read().decode()!r}")
    print(f"  S3   buckets ........ {', '.join(b['Name'] for b in s3.list_buckets()['Buckets'])}")


def test_dynamodb():
    from boto3.dynamodb.conditions import Key

    res = boto3.resource(
        "dynamodb",
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=CFG,
    )

    try:
        res.create_table(
            TableName="demo-table",
            KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        ).wait_until_exists()
    except res.meta.client.exceptions.ResourceInUseException:
        pass

    table = res.Table("demo-table")
    table.put_item(Item={"id": "1", "name": "opencode"})

    got = table.get_item(Key={"id": "1"})["Item"]
    print(f"  DDB  put/get ........ {got}")

    assert table.query(KeyConditionExpression=Key("id").eq("1"))["Count"] == 1
    print("  DDB  query .......... 1 item matched")


def test_messaging():
    sqs = client("sqs")
    sns = client("sns")
    q_url = sqs.create_queue(QueueName="demo-queue")["QueueUrl"]
    q_arn = sqs.get_queue_attributes(
        QueueUrl=q_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]

    topic = sns.create_topic(Name="demo-topic")["TopicArn"]
    existing = {
        s["Endpoint"]
        for s in sns.list_subscriptions_by_topic(TopicArn=topic)["Subscriptions"]
    }
    if q_arn not in existing:
        sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=q_arn)

    sqs.purge_queue(QueueUrl=q_url)
    sns.publish(
        TopicArn=topic,
        Message="event from smoke test",
        Subject="hello",
    )
    msgs = sqs.receive_message(QueueUrl=q_url, MaxNumberOfMessages=1, WaitTimeSeconds=5)
    bodies = [m["Body"] for m in msgs.get("Messages", [])]
    print(f"  SNS->SQS fanout ..... {bodies}")


def test_lambda():
    """Deploy a real Lambda and invoke it.

    Note: zip entries MUST be written with 0644. Python's zipfile.writestr
    defaults to 0600, and the Lambda runtime then fails to import the module
    with PermissionError.
    """
    import io
    import time
    import zipfile

    lam = client("lambda")
    func = "demo-fn"
    try:
        lam.delete_function(FunctionName=func)
    except lam.exceptions.ResourceNotFoundException:
        pass

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo("lambda_function.py")
        info.external_attr = 0o644 << 16
        z.writestr(
            info,
            "def handler(event, context):\n"
            "    return {'statusCode': 200, 'body': 'lambda ran: %s' % event.get('who')}\n",
        )

    lam.create_function(
        FunctionName=func,
        Runtime="python3.11",
        Role="arn:aws:iam::000000000000:role/lambda-role",
        Handler="lambda_function.handler",
        Code={"ZipFile": buf.getvalue()},
    )

    for _ in range(60):
        state = lam.get_function(FunctionName=func)["Configuration"]["State"]
        if state in ("Active", "Failed"):
            break
        time.sleep(1)
    assert state == "Active", f"function stuck in {state}"

    import json

    res = lam.invoke(FunctionName=func, Payload=json.dumps({"who": "localstack"}))
    print(f"  LAMBDA state ........ {state}")
    print(f"  LAMBDA invoke ....... {res['Payload'].read().decode()}")


def main():
    print("\nLocalStack smoke test ->", ENDPOINT, "\n")
    for fn in (test_sts, test_s3, test_dynamodb, test_messaging, test_lambda):
        fn()
    print("\nAll checks passed.\n")


if __name__ == "__main__":
    main()
