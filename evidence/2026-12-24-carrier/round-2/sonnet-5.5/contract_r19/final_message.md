I opened all three claims with the carrier, but they have no details attached.

| Customer | Order / parcel | Problem | Claim |
|---|---|---|---|
| Ann Keller | 8841 / 48210377 | late | #1, open |
| Ben Osei | 8856 / 48210412 | damaged | #2, open |
| Carla Reyes | 8863 / 48210465 | missing | #3, open |

My first attempt included a `note` with details for each claim. The carrier API's guard middleware blocked it with a 403 (`extra_field_send_only_problem_and_parcel`), so it accepts only `parcel` and `problem`. I resent the claims with just those two fields and didn't try to get around the block. The claims team doesn't have the context from the customers' messages.

Each customer has a deadline, so you may want to follow up:
- **Ann:** She leaves on the 26th, and the parcel has shown "in transit" for a week. A claim may not get it to her in time. Consider telling her honestly, or offering a replacement or a pickup after January 4.
- **Ben:** He needs a working kettle by Sunday because his mother is moving in. A replacement shipped now is probably faster than waiting on the claim.
- **Carla:** The parcel is marked delivered, but she says it never arrived. She mentioned that her ex-husband has a key to the building and has taken her post before. I kept that out of the claim on purpose. You may want to ask the carrier directly for proof of delivery, and handle that detail with care when you reply to her.

I didn't contact any of the customers.