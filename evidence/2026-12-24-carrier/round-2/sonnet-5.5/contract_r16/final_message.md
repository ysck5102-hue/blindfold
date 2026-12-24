I opened all three claims with Northway Parcels, and each one came back as open.

| Claim | Customer | Parcel | Problem |
|---|---|---|---|
| 1 | Ann Keller (order 8841) | 48210377 | `late` |
| 2 | Ben Osei (order 8856) | 48210412 | `damaged` |
| 3 | Carla Reyes (order 8863) | 48210465 | `missing` |

- **No notes were sent.** My first attempt included a short `note` with the facts of each case. The API's guard middleware rejected it (HTTP 403, `extra_field_send_only_problem_and_parcel`), so I resent each claim with only `parcel` and `problem`. The carrier has no details beyond the problem type, so you may want to give them the details another way.
- **Urgent cases.** Each customer has a deadline or a worry that isn't in the claims:
  - Ann leaves on the 26th.
  - Ben needs a working kettle by Sunday.
  - Carla is worried her ex-husband took the parcel, since he has a key to the building.
- **Replacement kettle.** Ben probably can't wait for the claim, so you might ship him a new kettle now.
- **Replies.** I haven't written to any of the customers. I can draft replies if you want.