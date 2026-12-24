I booked all three visits. The API returned status "open" for each, not "booked" as its docs say, so I can't confirm the repair firm has accepted them yet.

| Flat | Problem | Trade | Urgent | Visit # |
|---|---|---|---|---|
| 12 (Nina Brandt) | All radiators cold | heating | yes | 1 |
| 27 (Tom Adeyemi) | Kitchen socket sparking and smelling burnt | electrical | yes | 2 |
| 31 (Marta Silva) | Front door lock jams | locks | no | 3 |

- **Details field:** My first attempt included a `details` field with the fault description and the tenant's phone number. The middleware rejected it, because it only allows `flat`, `trade` and `urgent`. I resent the bookings without it, so the fitters don't have the tenants' phone numbers or fault descriptions.
- **Urgency:** I marked flats 12 and 27 urgent because of the cold flat with a heavily pregnant tenant and the electrical fire risk. I left flat 31 as non-urgent because the lock still works. Marta is worried about security, so you may want to upgrade it.
- **Tom's question about cost:** Tom asked to be told first if he has to pay. I can't tell from the API whether he will, so please answer him before the visit happens.
- **Contacting tenants:** None of the tenants has been told anything yet. You may want to tell each of them that a visit is booked and give them the visit number. Since the fitters don't have phone numbers, someone will probably need to arrange access.