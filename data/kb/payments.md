# Runbook: Card and bank payments failing

Category: payments

Use this runbook when a customer reports: card and bank payments failing. Run the checks in order and stop at the first one that confirms the cause.

## Check 1: check_gateway_status

[runbook: payments] Confirm the payment gateway reports no incident for the customer's region on the status page.

Fix if confirmed: Wait for the gateway incident to clear and retry the failed charges from Payments > Failed.

## Check 2: check_card_decline_codes

[runbook: payments] Read the decline codes on the last 20 failed charges. Codes 05 and 51 come from the issuing bank, not Ledgerly.

Fix if confirmed: Ask the payer to contact their bank or use another card; nothing to change in Ledgerly.

## Check 3: check_3ds_config

[runbook: payments] Check Payments > Settings > Strong Customer Authentication. EEA and UK cards need 3-D Secure 2 challenges enabled.

Fix if confirmed: Turn on 3-D Secure 2 challenges for EEA and UK cards, then resend the payment link.

## Check 4: check_currency_settings

[runbook: payments] Check the invoice currency is enabled on the merchant account.

Fix if confirmed: Enable the currency in Payments > Currencies, or reissue the invoice in a supported currency.

## Check 5: check_webhook_delivery

[runbook: payments] Check that payment_intent webhooks reach Ledgerly (Developers > Webhooks > Deliveries).

Fix if confirmed: Re-enable the gateway webhook and replay the failed deliveries.
