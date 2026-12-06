---
id: RB-MM-003
title: Invoice verification blocked in MIRO
module: MM
risk: low
action_type: send_instructions
keywords: [invoice verification, MIRO, MRBR, payment block, price variance, quantity variance, GR/IR]
---
## Symptoms
Vendor invoice entered via MIRO posts with status "Blocked for Payment", or MIRO stops with a balance/variance error.

## Likely causes
Price variance between PO and invoice exceeds tolerance key PP, quantity variance exceeds DQ (goods receipt not posted yet), or quality inspection block is active.

## Resolution steps
1. Open the invoice document in MIR4 and check the "Payment" tab and blocking reasons (price, quantity, date, manual).
2. Review PO History in ME23N to verify whether the corresponding MIGO goods receipt has been posted.
3. If goods receipt is missing, contact the warehouse team to post GR before releasing the invoice.
4. If there is a legitimate price difference, request buyer confirmation and update the PO or issue a credit memo.
5. Once variance is resolved, guide the AP specialist to release the blocked invoice in transaction MRBR.

## Do NOT
Force-release blocked invoices in MRBR without verifying goods receipt or buyer approval for price variances.

## Escalate to L2 when
GR/IR clearing account discrepancies persist across fiscal periods or tax code determination fails.
