# Runbook: Users cannot log in

Category: login

Use this runbook when a customer reports: users cannot log in. Run the checks in order and stop at the first one that confirms the cause.

## Check 1: check_account_locked

[runbook: login] Check whether the user is locked after 5 failed attempts.

Fix if confirmed: Unlock the user from Team > Members.

## Check 2: check_password_reset_tokens

[runbook: login] Check whether reset links expired (they last 30 minutes).

Fix if confirmed: Send a new reset link.

## Check 3: check_sso_idp_certificate

[runbook: login] Compare the SAML signing certificate fingerprint stored in Settings > SSO with the one the identity provider now sends. Okta and Entra rotate certificates yearly.

Fix if confirmed: Upload the identity provider's new signing certificate in Settings > SSO and ask users to sign in again.

## Check 4: check_2fa_device_drift

[runbook: login] Check for TOTP time drift on the user's authenticator.

Fix if confirmed: Ask the user to resync their authenticator app's time.

## Check 5: check_session_cookie_domain

[runbook: login] Check the custom domain's session cookie setting.

Fix if confirmed: Reset the cookie domain to the workspace's custom domain.
