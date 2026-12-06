---
id: RB-FI-002
title: GL account blocked for posting
module: FI
risk: low
action_type: send_instructions
keywords: [GL account, blocked, FS00, F5351, chart of accounts, posting block, company code]
---
## Symptoms
Posting fails with "G/L account XXXXXX is blocked for posting in company code YYYY" (message F5351).

## Likely causes
The GL account has the "Blocked for Posting" flag set at Chart of Accounts level or Company Code level in FS00, or the account is marked for deletion.

## Resolution steps
1. Open transaction FS00 and enter the GL account number and company code.
2. Navigate to the "Create/bank/interest" and "Control data" tabs and check the "Block" indicator.
3. Confirm whether the account was intentionally retired (e.g., replaced by a new reconciliation account).
4. If the account is deprecated, instruct the user to use the replacement GL account listed in the description.
5. If it should be active, submit a master-data unblock request to the GL Master Data Steward with cost center owner sign-off.

## Do NOT
Remove the posting block in FS00 directly without master data governance approval.

## Escalate to L2 when
The account is a reconciliation account linked to subledger postings (AP/AR/Asset) and blocks automated interfaces.
