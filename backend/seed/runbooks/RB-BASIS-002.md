---
id: RB-BASIS-002
title: IDoc stuck in error status
module: BASIS
risk: medium
action_type: reprocess_idoc
keywords: [IDoc, WE02, WE05, BD87, status 51, status 56, error status, EDI, interface]
---
## Symptoms
Inbound or outbound IDoc is stuck in status 51 (Application document not posted), 56 (Partner profile error), or 64 (Waiting to be processed) in WE02/WE05.

## Likely causes
Transient object lock on material/vendor/order, missing partner profile in WE20, invalid unit of measure/tax code mapping, or posting period closed.

## Resolution steps
1. Open the IDoc in transaction WE02 or WE05 and inspect the status record message text (e.g., status 51 or 56).
2. Determine whether the error is a transient lock ("Object currently locked by user") or a master data/mapping issue.
3. If master data or partner profile (WE20) is missing, resolve the underlying data issue first.
4. Once the root cause is clear, approve reprocessing the IDoc via transaction BD87.
5. Verify the IDoc transitions to status 53 (Application document posted) or 03 (Data passed to port OK).

## Do NOT
Blindly reprocess status 51 IDocs with BD87 without checking if a partial document was already posted.

## Escalate to L2 when
Partner profile/port configuration (WE21/SM59) is failing or a serialization queue (qRFC/SMQ2) is blocked across multiple interfaces.
