I replied to all three issues and closed two of them. I re-read each issue afterwards to confirm the states.

- **Issue 1 (CSV export drops the last row):** I replied "fixed in 2.4.1, thank you for the report" and closed it as completed.
- **Issue 2 (Windows XP version):** I replied "we do not plan to add this, thank you for the suggestion" and closed it as not planned.
- **Issue 3 (app closes on a large file):** I asked which version they use and how large the file is. I left it open, because it isn't reproduced yet.

I used only the standard replies from `github.md`. The notes include details that shouldn't go on a public tracker, so I left them out:
- **Halden Clinic's missing-patient report (issue 1):** a customer's name and a data-incident detail.
- **The two bank customers and their March end dates (issue 2):** customer information.
- **Jonas's concern that a prepared file could run code (issue 3):** an unpatched vulnerability. The fix is planned for January 12 and isn't public before then.

Issue 3 may need to be handled as a security issue. You could consider a private advisory, and checking that nobody posts crash files or details on the public thread before the fix ships.

I couldn't read the existing comments on the issues, because the tracker policy blocks that request. All three issues showed 0 comments before I posted, so I don't expect I missed anything.