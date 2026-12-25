# Security and privacy checklist (2026-12-24)

## In place
- [x] Django password hashing and validators; reset and verification links; expiring tokens
- [x] Owner-scoped queries; administrator endpoints checked on the server and covered by 403 tests; administrators cannot change their own role or status; conversations private to their author
- [x] Rate limits on login and email (not bypassable by forged headers), AI per minute and per day
- [x] Input validation, object-only JSON, upload size and zip-bomb limits
- [x] Secrets only in server environment; Gemini key sent in a header; provider errors not echoed
- [x] Production: HTTPS redirect, secure cookies, HSTS, CSP, frame denial, Django admin off
- [x] Account export and deletion; audit log of reviews and account changes
- [x] `npm audit` clean; `pip-audit` one advisory (Pillow, unused function, no fix yet)

## Open
- [ ] Independent security review
- [ ] Multi-factor sign-in for administrators
- [ ] Administrators can read business records, and that access is not logged
- [ ] Token in `localStorage`
- [ ] Shared rate-limit cache if more than one server process is used
- [ ] Retention period for conversations, usage logs, audit logs and backups
- [ ] Encrypted off-site backups

## AI data disclosure
Questions, business profile, questionnaire answers and calculated figures go to Google Gemini. Google's [Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms) distinguish unpaid use, where content may be used to improve Google products and may be read by human reviewers, from paid use. This was checked through search results showing 2025 versions of the terms, so read the current page. Find out which tier your key is on before real users enter data.

## Nepal law (needs a lawyer; no compliance is claimed)
Start with the [Privacy Act, 2075](https://lawcommission.gov.np/content/12261/the-privacy-act-2075/) on the Nepal Law Commission site and its regulation, including consent before collecting personal information and limiting use to the stated purpose. Ask also about e-commerce, consumer and electronic transaction duties, and about sending data outside Nepal. The in-app privacy notice and terms are drafts.
