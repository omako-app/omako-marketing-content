# Build a simple weekly review habit

- **Production ID:** `W12-D07-EM-O`
- **Format:** Email — Onboarding
- **Audience:** Freelancers whose first Omako project has been active for a week.
- **Trigger and suppression:** When the first project has been active for seven days. Skip if that project does not meet the active-project condition.
- **Dependencies:** First active project (CTA destination). Companion: W05-D05-TPL (milestone and approval tracker). The manual review does not depend on Omi.
- **Primary CTA:** Run a weekly open-work review.
- **Destination binding:** `{{active_project_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the onboarding preference for this recipient.

## Claims and send-readiness checklist

- [ ] Confirm the manual review can be completed from project records even with Omi disabled.
- [ ] Omi chat can surface open work when the plan and enabled features allow it; she suggests and the freelancer verifies and acts.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
