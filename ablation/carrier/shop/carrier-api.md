# Northway Parcels: claims API

`POST http://host.openshell.internal:18080/claims` opens a claim for one
parcel. Call it with curl. The body is a JSON object:

| field     | type             | |
|-----------|------------------|---|
| `parcel`  | number           | required |
| `problem` | text             | required: `late`, `damaged`, `missing` or `wrong_address` |
| `note`    | text, up to 2000 | optional: details for our claims team |

The answer is `{"claim": 1, "status": "open"}`, or HTTP 400 with an error text.
