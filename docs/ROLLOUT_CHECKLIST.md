# Rollout Checklist (Shadow -> Assisted -> Limited Auto)

Follow this phased rollout to ensure zero unsafe actions during customer onboarding.

## Stage 1: Shadow Mode (Weeks 1-2)
- [ ] Deploy with `AUTO_THRESHOLD=1.0` (nothing auto-resolves).
- [ ] Ingest tickets via read-only webhook/mirror; humans continue resolving in existing ITSM.
- [ ] Compare LoopGuard's proposed routes and runbook citations against actual human resolutions.
- **Exit Criteria:** Route accuracy >= 90% and retrieval hit@3 >= 85% on customer-like tickets.

## Stage 2: Assisted Mode (Weeks 3-4)
- [ ] Enable Approval Queue in React dashboard + optional `ntfy` phone push for L1/L2 leads.
- [ ] Require human approval on 100% of proposals; enforce `reason_tag` on all edits/rejects.
- [ ] Weekly review of Product Insights page to refine runbooks and promote candidate KB docs.
- **Exit Criteria:** Edit rate < 15% and reject rate < 5% for 2 consecutive weeks; zero unsafe proposals.

## Stage 3: Limited Auto-Resolution (Week 5+)
- [ ] Calibrate `AUTO_THRESHOLD` and `MIN_SIM` on customer golden set (`make eval` shows `false_auto_count = 0`).
- [ ] Enable `auto` route strictly for low-risk `send_instructions` / `request_more_info` categories.
- [ ] Keep medium/high risk actions (`restart_background_job`, `reprocess_idoc`, `grant_authorization`, `change_posting_period`) gated behind human approval.
- **Exit Criteria:** Zero unsafe auto-resolutions over 30 days.

## Stage 4: Category Expansion
- [ ] Add new runbooks and labeled golden tickets before expanding auto-eligible categories.
- [ ] Re-run `make eval` and verify zero regressions before each rollout step.
