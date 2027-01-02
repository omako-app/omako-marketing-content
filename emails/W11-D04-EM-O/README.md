# Check the invite before you send

- **Production ID:** `W11-D04-EM-O`
- **Format:** Email — Onboarding
- **Audience:** Freelancers with a saved first proposal draft that is still unsent.
- **Trigger and suppression:** When the first proposal draft is saved and has not been sent. Skip if it has already been sent or is no longer an unsent draft.
- **Dependencies:** First proposal draft (CTA destination). Companion: W08-D02-YT-D (invite and client view), W04-D06-YT-H (send and track response).
- **Primary CTA:** Review the recipient and send when ready.
- **Destination binding:** `{{proposal_draft_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the onboarding preference for this recipient.

## Claims and send-readiness checklist

- [ ] Check the current Contacts invite and access flow, including the sign-in address restriction.
- [ ] Confirm the Send to client action and link sharing; do not promise an automatically emailed proposal.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
