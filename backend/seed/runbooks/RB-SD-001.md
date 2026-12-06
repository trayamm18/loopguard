---
id: RB-SD-001
title: Pricing condition record missing in sales order
module: SD
risk: medium
action_type: send_instructions
keywords: [pricing, condition record, VK11, VK13, V1801, PR00, sales order, VA01, VA02]
---
## Symptoms
Sales order creation or billing fails with "Pricing error: Mandatory condition PR00 is missing" or condition record not found for material.

## Likely causes
Condition record for the material/customer/sales org combination has expired, was never maintained in VK11, or uses the wrong pricing date.

## Resolution steps
1. Open the sales order in VA02/VA03, go to item Conditions, and click "Analysis" to inspect the pricing procedure access sequence.
2. Check transaction VK13 for condition type PR00 (or relevant condition) using the Sales Org, Distribution Channel, and Material.
3. Verify the validity dates (`Valid From` / `Valid To`) against the sales order pricing date.
4. Submit the approved price list change to the Pricing Master Data team to maintain the condition record in VK11.
5. Return to VA02 and run "Update Pricing" (type B or C) on the affected order items after approval.

## Do NOT
Manually override mandatory base price conditions without commercial pricing approval.

## Escalate to L2 when
The pricing procedure determination (OVKK) or condition exclusion rule itself is misconfigured across all materials.
