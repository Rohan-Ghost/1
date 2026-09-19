#!/usr/bin/env python3
import boto3
from datetime import datetime, timezone, timedelta

client = boto3.client("logs", region_name="us-east-1")
group = "/aws/lambda/sf2-hybrid-pipeline"
streams = client.describe_log_streams(
    logGroupName=group, orderBy="LastEventTime", descending=True, limit=1
)["logStreams"]
if not streams:
    print("No log streams")
    raise SystemExit(1)
name = streams[0]["logStreamName"]
events = client.get_log_events(logGroupName=group, logStreamName=name, limit=100)["events"]
print(f"stream={name} events={len(events)}")
for ev in events[-30:]:
    print(ev["message"][:4000])
