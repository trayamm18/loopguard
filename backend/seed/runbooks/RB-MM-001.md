---
id: RB-MM-001
title: Purchase order release strategy blocked
module: MM
risk: low
action_type: send_instructions
keywords: [purchase order, PO, release strategy, ME29N, ME28, approval, workflow, blocked]
---
## Symptoms
A purchase order cannot be transmitted to the vendor or goods receipt fails because the PO is awaiting release approval.

## Likely causes
PO total net value crossed a release threshold, material group or plant changed after initial approval (re-triggering release), or the designated approver is out of office.

## Resolution steps
1. Open the purchase order in transaction ME23N and check the "Release strategy" tab in the header.
2. Note the current release code, release indicator, and pending approver level.
3. Ask the buyer to verify whether a recent price/quantity edit reset the release strategy.
4. Direct the designated approver to transaction ME29N (single PO) or ME28 (collective release) to approve the release code.
5. If the primary approver is unavailable, direct the requester to check the substitution setup in SBWP / workflow inbox.

## Do NOT
Bypass release strategy thresholds or split POs to avoid approval limits.

## Escalate to L2 when
No release strategy tab appears despite meeting criteria, or workflow agent determination fails (SWIA).
