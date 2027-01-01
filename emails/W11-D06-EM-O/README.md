# Review your first milestone invoice draft

- **Production ID:** `W11-D06-EM-O`
- **Format:** Email — Onboarding
- **Audience:** Freelancers with an unsent draft invoice created by their first milestone approval.
- **Trigger and suppression:** When the first milestone approval creates an unsent draft invoice. Skip if that draft is no longer unsent at send time.
- **Dependencies:** Unsent milestone invoice draft (CTA destination). Companion: W11-D06-YT-H (first milestone invoice walkthrough), W06-D05-TPL (GST invoice review worksheet).
- **Primary CTA:** Review the draft before sending.
- **Destination binding:** `{{milestone_invoice_draft_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the onboarding preference for this recipient.

## Claims and send-readiness checklist

- [ ] Milestone approval creates a draft only; the freelancer reviews and sends it.
- [ ] UPI ID or bank details are payee instructions, and payments are made outside Omako.
- [ ] GST settings support invoice review; the email does not promise filing.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
