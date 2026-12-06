# ADR-003: Deterministic Policy Engine for Routing

- **Status:** Accepted
- **Context:** Letting an LLM decide whether an action is safe to auto-execute introduces unacceptable risk if the model is overconfident or manipulated by ticket content.
- **Decision:** Route decisions (`auto`, `approval`, `escalate`) are computed exclusively by `decide_route()` in `app/agent/policy.py` using action risk tables, `contains_sensitive_action`, `pii_ok`, `MIN_SIM`, and `AUTO_THRESHOLD`.
- **Consequences:** Zero medium- or high-risk actions can ever auto-resolve, and thresholds can be calibrated deterministically against `golden.jsonl`.
