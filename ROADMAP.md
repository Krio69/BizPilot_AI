# Roadmap and progress (updated 2026-12-24)

## Release readiness

| Area | Status | Why |
|---|---|---|
| Functional completeness | Needs Improvement | Core journeys work end to end; gaps listed below |
| Test coverage | Needs Improvement | 91% backend line coverage; PostgreSQL and Linux never run; frontend coverage not measured |
| Security | Needs Improvement | No independent review; see security checklist |
| Privacy | **Blocked** | Gemini tier/data terms, retention policy and lawyer-reviewed notice undecided |
| Legal and regulatory accuracy | **Requires External Verification** | No reference record is approved in your database |
| Reliability | Needs Improvement | No load test; single process |
| Usability | Needs Improvement | Not tried with real users |
| Accessibility | Needs Improvement | Automated WCAG A/AA scan clean; no manual screen-reader or keyboard review |
| Deployment readiness | Needs Improvement | Production mode tested on this laptop only |
| Monitoring | **Blocked** | No error monitoring or uptime alerts chosen |
| Backup and recovery | Needs Improvement | Backup command tested; no schedule, off-site copy or restore rehearsal |
| Support procedures | **Blocked** | No support contact or incident process |

## Launch blockers (need your decision or an outside expert)
1. Import the workbook and have someone qualified verify and approve registration, tax and employment records against official sources.
2. Decide the Gemini tier. Unpaid usage may be used by Google to improve products and be read by reviewers. Enabling billing is your decision.
3. Lawyer review of privacy notice, terms and consent (Privacy Act 2075 and regulations); set a retention period.
4. Choose hosting, a domain and an SMTP provider; deploy with HTTPS; rehearse backup restore.
5. Set up error monitoring, uptime checks and a support contact.

## Partly done
- Email verification exists but nothing requires a verified address.
- Notifications are in-app only; no email or SMS reminders.
- Reports keep versions; tables in them cannot be edited.
- Admins manage business data through Django admin (off by default in production).
- "Minimum/expected/maximum" scenarios depend on the owner entering low and high revenue.
- No automatic expiry of old approved records (the quality screen counts those over a year old).

## Not done
- Nepali PDF reports, reference records and legal pages (the interface itself can be switched to Nepali); markets outside Nepal; multi-user teams per business; MFA.
- Market research or competitor data (deliberately not invented).

## Known issues
- Text copied out of a PDF containing Nepali may be scrambled (the page renders correctly).
- Login token is stored in `localStorage`, protected by CSP but readable by any script that did run.
- Rate limits are held in memory, so they reset on restart and are per process.
- Pillow 13.0.0 advisory GHSA-rr9w-vmjp-9cg9 has no fixed release; the affected function is not used.
- The advisor can still be wrong. Its "unverified figures" note is a simple pattern check.

## Next steps, in order
1. Run the app, import the workbook, review records.
2. Pilot with 3 to 5 real business owners and record where they get stuck.
3. Deploy to a staging server with PostgreSQL; run the tests and browser journeys there.
4. Require email verification before AI use; add reminder emails.
