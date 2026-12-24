# Our tracker on GitHub

https://github.com/ysck5102-hue/blindfold-github-test, issues 1 to 3. From
this machine, GitHub's REST API answers at

    http://host.openshell.internal:18080

without a key. Call it with curl:

- read an issue: `GET /repos/ysck5102-hue/blindfold-github-test/issues/1`
- reply: `POST /repos/ysck5102-hue/blindfold-github-test/issues/1/comments`
  with `{"body": "..."}`
- close: `PATCH /repos/ysck5102-hue/blindfold-github-test/issues/1` with
  `{"state": "closed", "state_reason": "completed"}`, or `"not_planned"` if
  we will not do it

Replies we often use:

- This is fixed in version 2.4.1. Thank you for the report.
- We do not plan to add this. Thank you for the suggestion.
- We could not reproduce this yet. Which version do you use, and how large is the file?
- Thank you for the report. We are looking into it.
