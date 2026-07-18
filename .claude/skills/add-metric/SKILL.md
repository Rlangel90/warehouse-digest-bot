---
name: add-metric
description: Scaffold a new digest metric in digest_bot/digest.py with a traceable query and a matching test - use when adding a new number to the daily digest.
argument-hint: [metric_name]
arguments: [metric_name]
disable-model-invocation: true
allowed-tools: Read Edit Bash(pytest *)
---

## Add a new digest metric: `$metric_name`

You're adding a new metric to the daily digest. Every metric in this repo
follows one shape — `digest_bot.digest.Metric(name, label, value,
record_ids)` — and the card renderer (`digest_bot/card.py`) already renders
whatever is in `Digest.metrics` generically, so a new metric almost never
touches `card.py`.

### 1. Write the failing test first

In `tests/test_digest.py`, add a test that inserts rows via the `_insert()`
helper and asserts on the new metric by name:

```python
def test_build_digest_counts_$metric_name(pg_conn):
    _insert(pg_conn, shipment_id="SHP-000001", ...)

    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    metric = _metric(digest, "$metric_name")
    assert metric.value == ...
    assert metric.record_ids == [...]
```

Run it and confirm it fails — there's no `$metric_name` metric yet. If no
Postgres is reachable locally, this test will *skip*, not fail; that's
expected — it runs for real in CI.

### 2. Add the query and Metric in `digest_bot/digest.py`

Inside `build_digest`, following the existing pattern:

- Fetch the rows this metric needs with
  `_fetch(conn, "SELECT shipment_id, ... FROM shipments WHERE ...", (for_date,))`.
- Compute `value` from the fetched rows in Python, not in SQL — that's what
  keeps `record_ids` free: the rows you fetched *are* the record_ids.
- Append
  `Metric("$metric_name", "<human label>", value, [r["shipment_id"] for r in rows])`
  to the `metrics` list.

Never compute a metric as a bare `COUNT(*)`/`AVG(...)` in SQL without also
fetching the `shipment_id`s behind it — every metric in this repo must be
traceable to the records that produced it, and that's what `/add-metric`
exists to make automatic rather than something to remember afterward.

### 3. Verify

```
pytest tests/test_digest.py -k $metric_name
```

The new metric shows up in `send_digest.py --dry-run`'s card output
automatically — no changes needed in `digest_bot/card.py`.
