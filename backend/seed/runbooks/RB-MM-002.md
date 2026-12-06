---
id: RB-MM-002
title: Goods receipt posting error in MIGO
module: MM
risk: low
action_type: send_instructions
keywords: [goods receipt, MIGO, M7021, M7022, deficit, quantity, delivery completed, storage location]
---
## Symptoms
Warehouse user cannot post goods receipt in MIGO; errors include "Deficit of PU Ordered qty", "PO item has no open quantity", or "Storage location not maintained".

## Likely causes
"Delivery Completed" indicator already set on PO item, overdelivery tolerance exceeded, material not extended to the receiving storage location, or PO not released yet.

## Resolution steps
1. Inspect the PO item in ME23N: confirm the PO is released, not deleted, and check the "Delivery" tab for the "Delivery Completed" checkbox.
2. Compare ordered quantity vs. already received quantity in the PO History tab.
3. Verify the receiving plant and storage location exist for the material in MM03 (General Plant Data / Storage 1).
4. If overdelivery occurred, instruct the buyer to adjust PO quantity or overdelivery tolerance in ME22N.
5. Re-attempt MIGO goods receipt (movement type 101) with the verified storage location and batch if batch-managed.

## Do NOT
Post unreferenced stock adjustments (movement type 501) as a workaround for a PO goods receipt.

## Escalate to L2 when
Material ledger valuation error or negative stock configuration block prevents posting across plants.
