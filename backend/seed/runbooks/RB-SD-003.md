---
id: RB-SD-003
title: Customer credit block on sales order or delivery
module: SD
risk: high
action_type: grant_authorization
keywords: [credit block, VKM3, VKM1, FD32, UKM_CASE, credit limit, overdue, sales order]
---
## Symptoms
Sales order or delivery is blocked with "Credit check failed" or static/dynamic credit limit exceeded; status shows Credit Block B.

## Likely causes
Customer open receivables plus current order value exceed the assigned credit limit, oldest open item is overdue beyond grace days, or risk class changed.

## Resolution steps
1. Check the customer credit exposure and overdue items in credit management (UKM_BP / FD32).
2. Review blocked documents in VKM3 (sales orders) or VKM5 (deliveries) to confirm the exact credit check rule triggered.
3. Ask Credit Control / Finance to verify whether recent customer payments are awaiting bank statement clearing (FEBAN/FF_5).
4. If Finance/Credit approves a one-time release or temporary limit increase, document the approval reference.
5. Release the specific document in VKM3 only after explicit Credit Control approval.

## Do NOT
Release credit-blocked orders without Credit Control sign-off or raise permanent credit limits without risk review.

## Escalate to L2 when
Credit exposure calculation appears corrupted and requires UKM_RVKRED07 / RVKRED77 reorganization.
