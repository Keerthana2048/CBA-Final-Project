"""AWS Lambda: validate the header row of a CSV uploaded to S3.

Trigger: S3 "ObjectCreated" event on the bucket (prefix raw/ recommended).
Runtime: Python 3.12. IAM role: s3:GetObject on the bucket + CloudWatch Logs.
Result is logged to CloudWatch and the object is tagged validation=passed|failed.
"""
import csv
import io
import json
import logging
import urllib.parse

import boto3

log = logging.getLogger()
log.setLevel(logging.INFO)
s3 = boto3.client("s3")

REQUIRED = {
    "cricket": {"match_id", "team1", "team2", "winner"},
    "football": {"home", "away", "gh", "ga"},
}


def detect_sport(headers: set):
    for sport, cols in REQUIRED.items():
        if cols <= headers:
            return sport
    return None


def validate_headers(headers: list) -> dict:
    sport = detect_sport(set(headers))
    if sport:
        return {"valid": True, "sport": sport}
    return {"valid": False, "sport": None,
            "reason": "header does not match cricket %s or football %s" % (sorted(REQUIRED["cricket"]), sorted(REQUIRED["football"]))}


def lambda_handler(event, context):
    results = []
    for rec in event["Records"]:
        bucket = rec["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(rec["s3"]["object"]["key"])
        # read only the first 64 KB: enough for the header row
        body = s3.get_object(Bucket=bucket, Key=key, Range="bytes=0-65535")["Body"].read().decode("utf-8", "replace")
        headers = next(csv.reader(io.StringIO(body)), [])
        res = {"key": key, **validate_headers([h.strip() for h in headers])}
        log.info(json.dumps(res))
        s3.put_object_tagging(Bucket=bucket, Key=key, Tagging={"TagSet": [
            {"Key": "validation", "Value": "passed" if res["valid"] else "failed"}]})
        results.append(res)
    return {"statusCode": 200, "body": json.dumps(results)}
