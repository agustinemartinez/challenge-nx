import boto3
from datetime import datetime, timezone
import os

CREATE_MAX_DAYS = int(os.environ.get("CREATE_DAYS", 90))
LAST_USED_MAX_DAYS = int(os.environ.get("LAST_USED_DAYS", 90))

iam = boto3.client("iam")


def get_access_key_last_used(access_key):
    access_key_id = access_key["AccessKeyId"]
    last_used_response = iam.get_access_key_last_used(AccessKeyId=access_key_id)
    last_used_date = last_used_response["AccessKeyLastUsed"].get("LastUsedDate")
    return last_used_date


def days_since_last_used(last_used_date):
    if last_used_date is None:
        return 0
    now = datetime.now(timezone.utc)
    return (now - last_used_date).days


def is_inactive(access_key):
    # último uso registrado superior a 90 días.
    last_used_date = get_access_key_last_used(access_key)
    inactivity_days = days_since_last_used(last_used_date)
    return inactivity_days > LAST_USED_MAX_DAYS


def is_older_than_limit(access_key):
    # fecha de creación superior a 90 días.
    create_date = access_key["CreateDate"]
    now = datetime.now(timezone.utc)
    key_age_days = (now - create_date).days
    return key_age_days > CREATE_MAX_DAYS


def lambda_handler(event, context):
    findings = []

    paginator = iam.get_paginator("list_users")
    for page in paginator.paginate():
        for user in page["Users"]:
            username = user["UserName"]
            access_keys = iam.list_access_keys(UserName=username)["AccessKeyMetadata"]
            for key in access_keys:
                last_used_date = get_access_key_last_used(key)
                is_older_key = is_older_than_limit(key)
                is_inactive_key = is_inactive(key)
                if is_older_key or is_inactive_key:
                    findings.append({
                        "UserName": username,
                        "AccessKeyId": key["AccessKeyId"],
                        "KeyStatus": key["Status"],
                        "CreateDate": key["CreateDate"].isoformat(),
                        "LastUsedDate": last_used_date.isoformat() if last_used_date else None,
                        "IsOlderThanLimit": is_older_key,
                        "IsInactive": is_inactive_key
                    })

    return {
        "createMaxDays": CREATE_MAX_DAYS,
        "lastUsedMaxDays": LAST_USED_MAX_DAYS,
        "findings": findings
    }
