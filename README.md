# warehouse-digest-bot

A daily digest bot that queries a Postgres warehouse for yesterday's
shipment activity and posts a summary card to a chat platform — the kind of
job that turns "go check the warehouse dashboard" into "it's already in your
inbox every morning."

This is a from-scratch demonstration build: synthetic shipment history, a
mocked chat webhook, and a disposable warehouse. It exists to show the
*pattern*, not to page anyone for real.

## The problem this demonstrates

Warehouse ops teams don't want to log into a dashboard every morning to see
how yesterday went — they want it pushed to them. But a naive digest bot has
sharp edges: report on "today" and you're describing data that's still
arriving; report a number without a way to double-check it and the first
time it looks wrong, nobody trusts the bot again. This repo builds a digest
bot that's designed around those two failure modes from the start.

## Architecture

```mermaid
flowchart LR
    WH[("Postgres warehouse<br/>shipments")]
    Settle["settlement guard<br/>(reject today/future)"]
    Build["digest_bot.digest<br/>build_digest()"]
    Card["digest_bot.card<br/>render_adaptive_card()"]
    Hook["chat webhook<br/>(Teams/Slack-style)"]
    Sched["GitHub Actions<br/>daily cron + workflow_dispatch"]

    Sched -- "--date override for replay/backfill" --> Build
    WH --> Build
    Build --> Settle
    Settle -- "raises UnsettledDateError for today/future" --> Build
    Build -- "every metric carries its record_ids" --> Card
    Card -- "Adaptive Card JSON" --> Hook
```

## Key design decisions

**Today is never reportable, on purpose.** `digest_bot/settle.py` rejects
any date `>= today` with `UnsettledDateError` before a single query runs.
There's no flag to override this — the CLI's `--date` is for replaying a
*past* day, never for forcing today. Data that's still arriving shouldn't
show up half-finished in a digest.

**Every number is traceable to the records behind it.** `build_digest`
doesn't just return counts — each `Metric` carries the `shipment_id`s that
back it (`record_ids`). If the card says "3 exceptions," you can always ask
the `Digest` object (or the audit trail around it) which three, rather than
trusting a number nobody can double-check.

**Replay/backfill is a first-class CLI flag, not a manual DB fix.**
`python send_digest.py --date 2026-07-01` rebuilds and resends any past
day's digest exactly as it would have gone out originally — useful when the
bot didn't run, or a downstream consumer missed the original post.

**Adaptive Cards, not a custom format.** Cards are rendered against the
public [adaptivecards.io](http://adaptivecards.io/schemas/adaptive-card.json)
schema and delivered using the standard Teams/Bot Framework incoming-webhook
envelope (`{"type": "message", "attachments": [...]}`). That's a real,
nameable, reusable format — not something invented for this demo.

**One daily cron is enough here.** logistics-etl-pipeline uses a dual-cron
DST-aware schedule because an idempotent upsert pipeline has to reason about
*which window* of data it's pulling. A digest bot doesn't have that
correctness pressure — landing an hour off across a DST transition just
means the email-equivalent arrives at 7am instead of 6am one day a year — so
this repo intentionally keeps a single cron rather than reusing that
machinery for its own sake.

**The scheduled workflow is fully self-contained.** There's no standing
warehouse or chat workspace behind this repo, so `digest.yml` seeds a fresh
Postgres and starts the mock chat webhook on every run, purely to
demonstrate the bot end to end on a schedule. A real deployment would point
the same functions at a standing warehouse and a real incoming webhook
instead.

## Repository layout

```
digest_bot/            settle guard, digest builder, card renderer, webhook client
mock_chat/             Flask stand-in for a chat platform's incoming webhook
scripts/                warehouse data seeder, secrets check
tests/                  pytest suite (mirrors digest_bot/, mock_chat/, scripts/)
.github/workflows/      CI (pytest + Postgres service) and the daily digest job
.claude/                custom add-metric skill (see CLAUDE.md)
send_digest.py          CLI entrypoint
docker-compose.yml      local Postgres for manual runs
```

## Running it locally

Requires Python 3.12+ and (optionally) Docker for a local Postgres.

```bash
git clone <this-repo>
cd warehouse-digest-bot
python -m venv .venv && source .venv/bin/activate   # .venv\Scripts\activate on Windows
pip install -r requirements-dev.txt
cp .env.example .env

# 1. Bring up a local warehouse and seed synthetic history
docker compose up -d postgres
python scripts/seed_warehouse.py --seed 42 --days 30

# 2. Start the mock chat webhook
python -m mock_chat.server &

# 3. Preview yesterday's digest without sending it
python send_digest.py --dry-run

# 4. Actually send it
python send_digest.py
```

Replaying a past day:

```bash
python send_digest.py --date 2026-07-01
```

Running the test suite (Postgres-backed tests skip gracefully if no
database is reachable — everything else runs regardless):

```bash
pytest
```

### Example output

```
$ python scripts/seed_warehouse.py --seed 42 --days 30
seeded 331 shipments into postgresql://postgres:postgres@localhost:5432/warehouse

$ python send_digest.py --dry-run
{
  "type": "AdaptiveCard",
  "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
  "version": "1.5",
  "body": [
    {
      "type": "TextBlock",
      "text": "Daily Warehouse Digest — 2026-07-17",
      "weight": "Bolder",
      "size": "Medium"
    },
    {
      "type": "FactSet",
      "facts": [
        {"title": "Shipments shipped", "value": "9"},
        {"title": "Shipments delivered", "value": "6"},
        {"title": "Exceptions raised", "value": "0"},
        {"title": "Avg. fulfillment time (hrs)", "value": "6.22"}
      ]
    }
  ]
}

$ python send_digest.py
INFO sent digest for 2026-07-17 (4 metrics)
```

## AI-assisted engineering

This repo is set up for AI-assisted development as a deliberate part of its
engineering. See `CLAUDE.md` for project conventions, and
`.claude/skills/add-metric/` for a custom Claude Code skill that scaffolds a
new digest metric — query, card fact, and test — with the traceability and
settlement-guard conventions built in rather than left to be remembered.

## Testing strategy

Test-first throughout: every module under `digest_bot/`, `mock_chat/`, and
`scripts/` has a matching `tests/test_*.py` written against the interface
before the implementation existed. The webhook client is tested with
`requests_mock` rather than a live endpoint; the Postgres-backed digest
tests run for real in CI against a service container, and skip locally if
no database is reachable.
