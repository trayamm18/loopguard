---
id: RB-FI-003
title: Automatic payment run failure
module: FI
risk: medium
action_type: restart_background_job
keywords: [payment run, F110, proposal, cancelled, payment medium, bank, DMEE]
---
## Symptoms
Weekly automatic payment run (F110) ends in error or job F110-* is cancelled; vendor payments or payment medium files are not generated.

## Likely causes
Bank master data missing IBAN/SWIFT, house bank configuration locked, payment proposal not deleted before re-run, or background print/DMEE job cancelled.

## Resolution steps
1. Open transaction F110 with the Run Date and Identification, then inspect the Proposal Log and Payment Run Log.
2. Identify whether the failure occurred in payment selection, posting, or payment medium generation (OBPM4/DMEE).
3. Check SM37 for the associated `F110-*` background job and read the spool/job log for the exact error.
4. Resolve missing vendor bank details (FK02/BP) or release any locked payment proposal items.
5. Restart the failed payment medium / print job after human approval and verify the generated payment summary.

## Do NOT
Delete an executed payment run that has already generated clearing documents (REGUH/REGUP). Never modify bank account numbers without dual control.

## Escalate to L2 when
Duplicate payment documents were posted or the DMEE XML bank interface fails validation at the bank gateway.
