# Add the right client contact

- **Production ID:** `W11-D02-EM-O`
- **Format:** Email — Onboarding
- **Audience:** Freelancers who have finished workspace setup but haven't added a client.
- **Trigger and suppression:** When workspace setup is complete and the workspace has no client. Skip if a client already exists or is added before send.
- **Dependencies:** Clients (CTA destination). Companion: W01-D06-YT-H (contact and approval owner), W11-D05-TPL (first-client setup checklist).
- **Primary CTA:** Add your first client.
- **Destination binding:** `{{clients_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the onboarding preference for this recipient.

## Claims and send-readiness checklist

- [ ] Clients supports creating a client and adding contacts; the example does not imply automated routing or separate permission roles for billing and approval.
- [ ] The example contact names and business are fictional.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
