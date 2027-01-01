# Set up your freelancer workspace

- **Production ID:** `W11-D01-EM-O`
- **Format:** Email — Onboarding
- **Audience:** Freelancers who have just created their first Omako workspace.
- **Trigger and suppression:** When the recipient creates their first workspace. Subsequent workspace creations do not qualify.
- **Dependencies:** Workspace Settings (CTA destination). Companion: W11-D05-TPL (first-client setup checklist), W11-D02-YT-D (onboarding demo).
- **Primary CTA:** Complete your workspace details.
- **Destination binding:** `{{workspace_settings_url}}`; use the verified destination for this send. Bind `{{unsubscribe_url}}` to the onboarding preference for this recipient.

## Claims and send-readiness checklist

- [ ] Workspace Details and the fields named are present for the workspace owner.
- [ ] GSTIN is only for GST-registered recipients; the copy makes no filing claim.
- [ ] Resolve the CTA and unsubscribe variables in the ESP and verify both destinations before scheduling.
