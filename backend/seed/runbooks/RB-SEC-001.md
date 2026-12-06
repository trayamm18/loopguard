---
id: RB-SEC-001
title: Missing authorization or role access (SU53)
module: SECURITY
risk: low
action_type: send_instructions
keywords: [authorization, SU53, role, PFCG, missing access, no authorization, SU01, access rights]
---
## Symptoms
User receives "You are not authorized to use transaction XXXX" or an authorization check fails inside an ERP screen.

## Likely causes
Required role is not assigned to the user ID in SU01, role validity dates expired, user master comparison is incomplete, or org-level values (company code/plant) are missing.

## Resolution steps
1. Instruct the user to immediately run transaction `/nSU53` in the same session right after the error occurs.
2. Ask the user to capture the SU53 output (authorization object, field values, and transaction code) and attach it to the ticket.
3. Check the user's current role assignments and validity dates in SU01 / User Access lookup.
4. If the user already has the role but org values are restricted, verify manager approval before requesting a role grant.
5. For standard self-service troubleshooting, share the SU53 capture steps; for new role assignments, route to Security approval.

## Do NOT
Assign SAP_ALL or broad administrative profiles. Never grant production roles without manager and Security approval.

## Escalate to L2 when
Segregation of Duties (SoD) conflict is flagged in GRC or the missing object affects a standard SAP technical/batch user.
