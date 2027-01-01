# A calmer way to chase an invoice

- **Production ID:** `W03-D02-EM-W`
- **Format:** Email — Waitlist nurture
- **Audience:** Waitlisted freelancers who follow up on their own client invoices.
- **Trigger and suppression:** Three days after W02-D02-EM-W was sent, only while still opted in and waiting. Suppress on opt-out or access grant.
- **Dependencies:** W03-D05-TPL (payment follow-up scripts; CTA destination). Companion demo: W03-D02-YT-D.
- **Primary CTA:** Get the payment follow-up scripts.
- **Destination binding:** `{{payment_follow_up_scripts_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the waitlist nurture preference for this recipient.

## Claims and send-readiness checklist

- [ ] The client pays outside Omako, and the freelancer records receipts and any TDS withheld.
- [ ] The reminder is fictional and does not present TDS handling as tax advice.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
