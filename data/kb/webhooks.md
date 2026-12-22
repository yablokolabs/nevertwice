# Runbook: API calls or webhooks failing

Category: webhooks

Use this runbook when a customer reports: api calls or webhooks failing. Run the checks in order and stop at the first one that confirms the cause.

## Check 1: check_api_key_scope

[runbook: webhooks] Check the API key's scopes match the endpoint being called.

Fix if confirmed: Create a key with the needed scope.

## Check 2: check_rate_limit_429

[runbook: webhooks] Check for HTTP 429 responses in Developers > Logs.

Fix if confirmed: Add retries with backoff; limits are 100 requests per minute.

## Check 3: check_webhook_endpoint_tls

[runbook: webhooks] Check the customer's endpoint presents a valid TLS certificate.

Fix if confirmed: Ask the customer to renew their endpoint's certificate.

## Check 4: check_webhook_signature_secret

[runbook: webhooks] Check when the webhook signing secret was last rolled in Developers > Webhooks. Receivers still verifying with the old secret reject every event.

Fix if confirmed: Ask the customer to update their receiver to the current signing secret, then replay the rejected events.

## Check 5: check_payload_version

[runbook: webhooks] Check the webhook payload version against the receiver's parser.

Fix if confirmed: Pin the webhook to the version the receiver expects.
