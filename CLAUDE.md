# CLAUDE.md

Project context and conventions for working on this repo with Claude Code.
This file is part of the repo's deliberate engineering — it documents how
the project is meant to be worked on, the same way a CONTRIBUTING.md would.

## What this is

A demonstration digest bot: query a Postgres warehouse for yesterday's
shipment activity, render it as an Adaptive Card, post it to a chat
platform's incoming webhook. Everything external is mocked (`mock_chat/`) or
synthetic (`scripts/seed_warehouse.py`) — there is no real warehouse or chat
workspace behind this repo, and there never should be. See `README.md` for
the architecture and design rationale.

## Conventions

- **Test-first.** Every module under `digest_bot/`, `mock_chat/`, and
  `scripts/` has a matching `tests/test_*.py`. Write the failing test
  against the interface you want before writing the implementation.
- **Today is never reportable.** `digest_bot/settle.py`'s `assert_settled`
  guard runs before any query does. Never add a code path that builds or
  sends a digest for `today` or a future date, even behind a flag — that's
  the one rule this repo doesn't bend for convenience.
- **Every metric carries its own record_ids.** A `Metric` isn't just a
  number — it's a number plus the `shipment_id`s that produced it
  (`digest_bot/digest.py`). If you add a metric that can't say which records
  back it, it isn't done yet. See `.claude/skills/add-metric/` for the
  scaffold that builds this in automatically.
- **Conventional commits, plain history.** `feat:`, `fix:`, `test:`,
  `docs:`, `chore:` prefixes; no co-author trailers, no "generated with"
  lines — this repo's history should read like any other human-authored
  project.

## Guardrails

- `scripts/check_secrets.py` is wired into `.pre-commit-config.yaml` and
  runs in CI. It's a generic pattern check (private key blocks, AWS-style
  key IDs, obviously hardcoded secrets/tokens/passwords, and the literal
  `.env` file) — not a claim of comprehensive secret detection.
- Never call a real chat webhook or point this repo at a real warehouse.
  If a task seems to need one, extend `mock_chat/server.py` or
  `scripts/seed_warehouse.py` instead.
- Never commit `.env`. `.env.example` documents every variable with a
  placeholder value only.

## Adding a new metric

Use the `/add-metric` skill (`.claude/skills/add-metric/SKILL.md`) rather
than hand-rolling one. It scaffolds the query, the card fact, and the test
in the shape this repo already uses — including the record_ids traceability
convention above, so it isn't something you have to remember to add
afterward.

## Running things

```bash
pip install -r requirements-dev.txt
pytest                              # Postgres-backed tests skip without a reachable DB
docker compose up -d postgres       # if you want those tests to actually run
python scripts/seed_warehouse.py --seed 42 --days 30
python -m mock_chat.server &
python send_digest.py --dry-run
```
