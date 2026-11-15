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
