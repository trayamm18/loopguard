---
id: RB-FI-001
title: Posting period closed for company code
module: FI
risk: high
action_type: change_posting_period
keywords: [posting period, closed, OB52, F5201, FI, open period, November, fiscal period]
---
## Symptoms
Users receive "Posting period YYYY/MM is not open for variant" (e.g., message F5201) when posting vendor invoices, journal entries, or billing documents.

## Likely causes
Month-end close completed and period closed in table T001B (OB52), or the user's authorization group is not open for the target account type (S, D, K, M, A).

## Resolution steps
1. Confirm the company code, fiscal year, posting period, and account type affected.
2. Check current open periods in transaction OB52 for the company code's posting period variant.
3. Verify with the Finance Controller whether a temporary posting window is approved for month-end accruals or late invoices.
4. Once Finance approves, open the target period range in OB52 for the specific authorization group only.
5. Notify the requester to re-attempt the posting and schedule closing the period again after completion.

## Do NOT
Open posting periods for all account types or without explicit Finance Controller approval. Never auto-open closed fiscal years.

## Escalate to L2 when
The previous fiscal year is closed after audit sign-off, or multiple company codes are affected during global close freeze.
