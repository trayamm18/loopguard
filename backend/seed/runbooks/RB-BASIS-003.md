---
id: RB-BASIS-003
title: Background job cancelled
module: BASIS
risk: medium
action_type: restart_background_job
keywords: [background job, cancelled, job log, SM37, ST22, variant, batch job, nightly]
---
## Symptoms
Scheduled job shows status "Cancelled" in SM37 or finance/logistics reports are missing.

## Likely causes
Missing variant, missing authorization for the job user, locked object, short dump, or background work process resource shortage.

## Resolution steps
1. Open the job overview (SM37), find the job and open its job log.
2. Read the last message in the log to find the cancel reason.
3. If a short dump is mentioned, check the dump list (ST22) for the same timestamp.
4. Fix the cause (restore the variant, correct the authorization, release the lock).
5. Reschedule or restart the job after approval and confirm it finishes with status "Finished".

## Do NOT
Restart the job repeatedly before reading the log. Never change the job user without approval.

## Escalate to L2 when
The same job fails again after the fix, or the dump points to custom ABAP code or database tablespace exhaustion.
