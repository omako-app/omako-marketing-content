# Your access is ready

- **Production ID:** `W10-D02-EM-W`
- **Format:** Email — Waitlist nurture
- **Audience:** Waitlist recipients who have been granted access but have not yet activated.
- **Trigger and suppression:** Trigger only after access is granted and the recipient's access path is verified. On grant, skip all unsent nurture steps. Suppress if already activated or already sent; send once.
- **Dependencies:** Recipient-specific verified access path (CTA destination); no template or demo required.
- **Primary CTA:** Open your verified access link.
- **Destination binding:** `{{verified_access_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the waitlist nurture preference for this recipient.

## Claims and send-readiness checklist

- [ ] The grant exists for this recipient and the access link works for the intended account.
- [ ] The link and sign-in instructions match the actual access path before sending.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
