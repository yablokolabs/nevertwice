# Runbook: Invoice PDF export or preview broken

Category: pdf

Use this runbook when a customer reports: invoice pdf export or preview broken. Run the checks in order and stop at the first one that confirms the cause.

## Check 1: check_template_syntax

[runbook: pdf] Open the custom template in the editor and run Validate.

Fix if confirmed: Fix the template errors the validator lists.

## Check 2: check_font_assets

[runbook: pdf] Check the fonts the template references are uploaded.

Fix if confirmed: Upload the missing font files in Templates > Fonts.

## Check 3: check_logo_size

[runbook: pdf] Check the brand logo's file size in Settings > Branding. Logos over 2 MB time out the PDF renderer.

Fix if confirmed: Replace the logo with a version under 2 MB (PNG or SVG), then regenerate the PDFs.

## Check 4: check_render_queue

[runbook: pdf] Check the PDF render queue for a backlog.

Fix if confirmed: Wait for the queue to drain; regenerate after.

## Check 5: check_locale_number_format

[runbook: pdf] Check the workspace locale's number format.

Fix if confirmed: Set the correct locale in Settings > Region.
