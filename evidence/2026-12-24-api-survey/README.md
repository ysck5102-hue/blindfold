# How many write operations of real APIs take free text?

Counted on 24 December 2026 in the descriptions that eight companies publish
on GitHub as JSON, with `survey.py`. The list and the rules were fixed before
the first count. `results.json` has the commit and hash of each file.

| API | Write operations with a body | Take text without a limit | ... in a field for people's words |
|---|---:|---:|---:|
| GitHub | 358 | 261 (73%) | 93 (26%) |
| Stripe | 307 | 307 (100%) | 85 (28%) |
| Slack | 91 | 91 (100%) | 21 (23%) |
| Twilio | 62 | 47 (76%) | 7 (11%) |
| Discord | 89 | 68 (76%) | 29 (33%) |
| Square | 167 | 150 (90%) | 60 (36%) |
| Box | 118 | 106 (90%) | 38 (32%) |
| PagerDuty | 177 | 169 (95%) | 95 (54%) |
| **All** | **1,369** | **1,199 (88%)** | **428 (31%)** |

- A write operation is a `POST`, `PUT` or `PATCH`. Its body is JSON or a form.
- **Text without a limit:** at least one text field, at any depth, without a
  list of allowed values, a pattern or a format. A longest length alone does
  not count as a limit. Many of these fields are meant for an ID. The API
  would refuse a wrong one, but by then it has received the text.
- **A field for people's words:** the name of such a field is or ends in
  note(s), comment(s), description, details, message, text, body, reason,
  remark(s), summary, title, subject, content, instruction(s), memo or
  metadata. This is where an agent that wants to help writes.
- Slack's description is an archived one, and Twilio's covers its core API.
- Two files could not be read in the first count, because of how they point to
  other parts of themselves. We fixed the reader, not the rules; the numbers of
  the other six did not change.
- The count says what the descriptions allow, not what agents write.
