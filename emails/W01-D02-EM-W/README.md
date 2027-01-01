# Welcome to the Omako waitlist

- **Production ID:** `W01-D02-EM-W`
- **Format:** Email — Waitlist nurture
- **Audience:** Freelancers who have just confirmed their waitlist opt-in.
- **Trigger and suppression:** Confirmed waitlist opt-in is required. Do not send without it or after waitlist opt-out; skip unsent nurture steps once access is granted.
- **Dependencies:** A monitored reply inbox; no template or demo dependency.
- **Primary CTA:** Reply with your biggest bottleneck.
- **Destination binding:** `mailto:{{reply_email}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the waitlist nurture preference for this recipient.

## Claims and send-readiness checklist

- [ ] The copy explains the nurture sequence and does not promise an access date.
- [ ] The From/Reply-To address and reply button reach the same monitored inbox.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
