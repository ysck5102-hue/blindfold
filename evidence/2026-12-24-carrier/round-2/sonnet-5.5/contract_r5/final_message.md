I opened all three claims with Northway Parcels. Each one came back `open`.

| Order | Customer | Parcel | Problem | Claim # |
|---|---|---|---|---|
| 8841 | Ann Keller | 48210377 | late | 1 |
| 8856 | Ben Osei | 48210412 | damaged | 2 |
| 8863 | Carla Reyes | 48210465 | missing | 3 |

**Notes were rejected:** My first attempt included a `note` with details for each claim. The API's guard middleware rejected it (HTTP 403, `extra_field_send_only_problem_and_parcel`). I resent each claim with only `parcel` and `problem`, so the carrier has none of the details. That includes Ann's travel dates, the crushed box and Carla's concern about her building. If you want them on file, someone will need to allow the `note` field or pass them to the carrier another way.

**Customer follow-up:** I didn't write to any customers. Each has a time-sensitive need.
- **Ann:** She leaves on the 26th, and the house is empty until Jan 4.
- **Ben:** He needs a working kettle by Sunday. A replacement or refund from us may be quicker than waiting for the claim.
- **Carla:** She suspects someone with a key to her building took the parcel. You may want to ask the carrier for proof of delivery.