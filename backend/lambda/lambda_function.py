"""GET /donuts?store=1  ->  one store's info + donuts, via a DynamoDB Query (not a Scan)."""
import json
import os
from decimal import Decimal

import boto3
import amazondax
from boto3.dynamodb.conditions import Key

TABLE = amazondax.AmazonDaxClient.resource(
    endpoint_url=os.environ["DAX_ENDPOINT"]
).Table(os.environ["TABLE_NAME"])

CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET,OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Content-Type": "application/json",
}


def _plain(v):
    # DynamoDB numbers come back as Decimal; JSON needs int/float.
    if isinstance(v, Decimal):
        return int(v) if v % 1 == 0 else float(v)
    raise TypeError(type(v))


def _reply(status, body):
    return {"statusCode": status, "headers": CORS, "body": json.dumps(body, default=_plain)}


def lambda_handler(event, context):
    params = event.get("queryStringParameters") or {}
    store = (params.get("store") or "1").strip().lower().removeprefix("s#").removeprefix("store")

    if store == "all":
        stores = ["1", "2"]
    elif store.isalnum():
        stores = [store]
    else:
        return _reply(400, {"error": "Invalid store parameter"})

    results = []

    for s in stores:
        pk = f"s#{s}"

        resp = TABLE.query(
            KeyConditionExpression=Key("pk").eq(pk)
        )

        items = resp["Items"]

        info = next((i for i in items if i["sk"] == pk), None)

        donuts = [
            {
                "id": i["sk"],
                "name": i.get("name"),
                "image": i.get("image"),
                "hype": i.get("hype")
            }
            for i in items
            if i["sk"].startswith("d#")
        ]

        donuts.sort(
            key=lambda d: int(d["id"][2:])
            if d["id"][2:].isdigit() else 0
        )

        if info is not None or donuts:
            results.append({
                "store": s,
                "city": info.get("city") if info else None,
                "donuts": donuts
            })


    if not results:
        return _reply(404, {"error": f"store {store} not found"})

    if store == "all":
        return _reply(200, {
            "stores": results
        })

    return _reply(200, results[0])
