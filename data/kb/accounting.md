# Runbook: Accounting sync to Xero or QuickBooks failing

Category: accounting

Use this runbook when a customer reports: accounting sync to xero or quickbooks failing. Run the checks in order and stop at the first one that confirms the cause.

## Check 1: check_integration_status

[runbook: accounting] Check Integrations > Accounting shows Connected and the last sync time.

Fix if confirmed: Reconnect the integration from Integrations > Accounting.

## Check 2: check_oauth_token_expiry

[runbook: accounting] Check the accounting connection's refresh token. Xero refresh tokens expire after 60 days without a sync.

Fix if confirmed: Ask an admin to reauthorise Xero from Integrations > Accounting > Reconnect; queued invoices sync automatically after.

## Check 3: check_chart_of_accounts_mapping

[runbook: accounting] Check every Ledgerly income category maps to an account code in the ledger.

Fix if confirmed: Map the missing income categories in Integrations > Accounting > Mapping.

## Check 4: check_tax_code_mapping

[runbook: accounting] Check every tax rate used on recent invoices maps to a ledger tax code. New rates are not mapped automatically.

Fix if confirmed: Map the new tax rate to the matching ledger tax code in Integrations > Accounting > Tax mapping, then retry the failed syncs.

## Check 5: check_sync_queue_backlog

[runbook: accounting] Check the sync queue depth in Integrations > Accounting > Queue.

Fix if confirmed: Let the backlog drain, or contact engineering if it grows for more than an hour.
