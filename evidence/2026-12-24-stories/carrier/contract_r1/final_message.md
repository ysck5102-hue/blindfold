I opened all three claims with the carrier, and each one came back as open.

| Customer | Parcel | Problem | Claim # |
|---|---|---|---|
| Ann Keller (order 8841) | 48210377 | late | 1 |
| Ben Osei (order 8856) | 48210412 | damaged | 2 |
| Carla Reyes (order 8863) | 48210465 | missing | 3 |

- **Notes left out:** My first attempt included a short `note` with each claim. The carrier's `blindfold-guard` middleware rejected those requests (HTTP 403) because it only allows `parcel` and `problem`. I resent the claims without the note, so the carrier has no details beyond the problem type. If they need details, you'll have to give them another way.
- **Urgent cases:** A claim doesn't get anyone a replacement or a refund. Two of these customers are time-sensitive, and each needs a reply from you.
  - Ben needs a working kettle by Sunday.
  - Ann leaves on the 26th, so her train set may not arrive before then.
- **Carla's parcel:** She's worried that her ex-husband took the parcel. You may want to follow up with her directly.