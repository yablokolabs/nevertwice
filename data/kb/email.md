# Runbook: Invoice emails not received

Category: email

Use this runbook when a customer reports: invoice emails not received. Run the checks in order and stop at the first one that confirms the cause.

## Check 1: check_email_bounce_list

[runbook: email] Look up the recipient on Email > Suppressions. A hard bounce suppresses all later mail.

Fix if confirmed: Remove the address from suppressions after the customer confirms it is valid, then resend.

## Check 2: check_spam_reputation

[runbook: email] Check the sending domain's reputation score in Email > Deliverability.

Fix if confirmed: Pause bulk sends for 24 hours and warm the domain up again.

## Check 3: check_sender_domain_dns

[runbook: email] Verify SPF and DKIM for the custom sending domain in Settings > Email domain. A DNS provider change often drops the DKIM CNAME.

Fix if confirmed: Re-add the two DKIM CNAME records shown in Settings > Email domain at the new DNS provider, wait for verification, then resend.

## Check 4: check_email_template_errors

[runbook: email] Preview the invoice email template for broken merge tags.

Fix if confirmed: Fix the merge tags and send a test email.

## Check 5: check_rate_limits

[runbook: email] Check Email > Activity for throttling at the recipient's provider.

Fix if confirmed: Spread the send over a few hours.
