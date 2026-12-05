# AGENTS.md — rules for AI coding agents working on Paytm Saathi

The full product and build spec is in `docs/SAATHI_2.0_SPEC.md`. Read it before making changes, and work one milestone (Section 14) at a time.

## Non-negotiable rules
1. **No LLM money maths.** All amounts (gap, pay-now, affordability, compensation, scores) come from deterministic functions in `core/decision` or `core/signals`, with unit tests.
2. **Evidence on every number.** Store `source`, `source_ref`, `observed_at` for every fact shown to users. Reject LLM output that contains numbers not present in case facts.
3. **Commission never ranks.** Never pass commission, payout or margin fields into option scoring.
4. **Consent first.** Never fetch Account Aggregator data without an active consent for that purpose. On revoke, delete data tied to the consent.
5. **Family scopes at the gateway.** Every tool call made on someone's behalf must pass the scope check. `move_owner_money` is never grantable.
6. **Write tools need approval.** No write tool runs without a fresh approval record. Every write carries an idempotency key.
7. **Don't invent external APIs.** Build behind interfaces with mocks first. Real adapters follow official docs; mark unknowns `TODO(verify)`.
8. **Rules live in config.** Regulatory timelines, caps and weights go in `config/rules/*.yaml` with `source` and `last_verified`.
9. **No secrets or real PII in the repo.** Use `.env` and synthetic fixtures only.
10. **Don't break v1.** Money SOS, hospital-bill and failed-UPI playbooks, the MCP gateway and the live timeline must keep working.

## Conventions
- Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, pytest. Type hints everywhere; `ruff` + `mypy` clean.
- Flutter stable, Riverpod, go_router, dio. `flutter analyze` clean.
- React + TypeScript + Tailwind for web.
- Small, focused commits. Update `CHANGELOG.md` at the end of each milestone.
- Before finishing a task: run tests, list what changed, and list any `TODO(verify)` items you added.

## Rules for the AI coding agent

1. **Gemini for voice and reasoning.** Use the Gemini Live API for real-time voice and Gemini models on Vertex AI for reasoning and tool calling. Remove other speech and LLM providers from the hackathon build (keep them behind the existing interfaces, switched off).
2. **No LLM money maths.** Amounts come only from the deterministic decision engine. The agent may read numbers out; it may never produce them.
3. **Write actions are gated.** Filing a claim, accepting a loan, sending a payment link or pre-auth request needs a valid approval token (Section 5). No token, no call, no exceptions; add tests that try to bypass it.
4. **Real sandboxes, no hand-made mocks** for AA and NHCX. Keep mocks only as an offline fallback behind a flag (`INTEGRATIONS_MODE=sandbox|offline`), off by default.
5. **Don't invent endpoints.** Follow the provider's official docs for AA, NHCX and Gemini. Mark anything unverified `TODO(verify)` and list them at the end of each task.
6. **Measure, don't claim.** Latency and accuracy numbers shown in the demo come from the test harness output, not from estimates.
7. **Secrets in Secret Manager**, never in the repo. Synthetic people and test accounts only.