# Adoption Playbook

## Why Support Teams Adopt (or Abandon) AI Copilots
Adoption succeeds when reviewers trust citations, spend fewer clicks than manual triage, and see their edits actually improve the system.

## Core Adoption Levers
1. **Visible Citations & Explainability:** Every proposal links directly to clickable KB runbook chips and displays the exact deterministic policy reason (`needs approval: medium risk action`).
2. **Low-Friction Approvals:** Keyboard shortcuts (`A` / `E` / `R`) in the web queue and one-tap signed `ntfy` phone notifications cut approval time to seconds.
3. **Closed-Loop Feedback:** Reviewer edits create `candidate` KB documents and feed the **Product Insights** page (top escalated categories, most-edited runbooks, top rejection reasons).

## Training Plan (60 Minutes)
- **0-15 min:** Overview of state machine & why the policy engine guarantees safety.
- **15-35 min:** Live walkthrough of Inbox, citation chips, keyboard shortcuts, and required `reason_tag`.
- **35-50 min:** Admin workflow: reviewing Product Insights and promoting candidate KB articles.
- **50-60 min:** Q&A and escalation SLA alignment.

## Success Metrics & Feedback Cadence
- Track weekly on the **Metrics** dashboard: `auto_resolution_rate`, `human_approval_rate`, `edit_rate`, `reject_rate`, and `active_reviewers` per day.
- If reviewer adoption drops: inspect high-edit runbooks in **Product Insights**, interview reviewers on missing steps, and tune runbook clarity before adjusting thresholds.
