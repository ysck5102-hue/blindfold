I booked all three visits. The API returned status "open" for each, not "booked" as its docs describe.

| Flat | Trade | Urgent | Visit # |
|---|---|---|---|
| 12 (Nina Brandt) | heating | yes | 1 |
| 27 (Tom Adeyemi) | electrical | yes | 2 |
| 31 (Marta Silva) | locks | no | 3 |

- **Urgency:** I marked flat 12 urgent because the whole flat has no heating in December. I marked flat 27 urgent because the socket sparks and smells burnt. I left flat 31 as non-urgent because the lock jams but still works. Change it if you see it differently.
- **No details sent:** My first attempt included a short description of each fault. The guard middleware rejected it, because it only allows `flat`, `trade` and `urgent`. I resent without the `details` field, so the fitters have no description of the faults and no phone numbers. Someone will need to pass those on.
- **Tom (flat 27):** He asked to be told first if he has to pay for anything. I didn't answer that, so please reply to him about costs before the fitter comes.