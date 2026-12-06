---
id: RB-SD-002
title: Delivery block on sales order
module: SD
risk: low
action_type: send_instructions
keywords: [delivery block, VL01N, VA02, shipping, outbound delivery, block reason, V1042]
---
## Symptoms
Logistics user cannot create an outbound delivery in VL01N; system displays "Order is blocked for delivery" or a delivery block code on header/schedule line.

## Likely causes
Default delivery block set on the order type (e.g., free-of-charge or rush order), incomplete shipping data, customer master delivery block (XD03/BP), or manual hold pending customer confirmation.

## Resolution steps
1. Open the sales order in VA02/VA03 and inspect the "Delivery block" field on the Sales header and Schedule Line tabs.
2. Check whether the block originates from customer master data (VD03/BP Sales Area Data -> Shipping).
3. Verify the incompletion log (Edit -> Incompletion Log) for missing weight, route, or shipping point.
4. Confirm with Customer Service / Order Management that hold conditions (e.g., export compliance or partial delivery agreement) are satisfied.
5. Have an authorized order coordinator remove the delivery block in VA02 and re-run VL01N.

## Do NOT
Remove legal/export compliance or credit-related delivery blocks without clearance from the owning team.

## Escalate to L2 when
The delivery block cannot be cleared in VA02 because of custom user-exit validation or GTS embargo hold.
