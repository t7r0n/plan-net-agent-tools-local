# Plan Net Agent Tools Local

Local, offline-first agent tools for CMS Plan-Net style provider directories.

The project turns a FHIR-like provider directory into compact intent-level tools such as provider search, network checks, language matching, accessibility filtering, and next-available appointment lookup. It is built for local evaluation and demos with deterministic synthetic data; no external API is required.

## Problem shape

Local agent-callable tools for CMS Plan-Net style provider directories.

## What the harness exercises

- Deterministic synthetic Plan-Net style corpus with practitioners, organizations, locations, plans, availability, language, accessibility, and source lineage.
- Typed member-intent tools over raw resource access: `find_practitioner`, `network_check`, `accepts_new_patients`, `next_available`, `geo_search`, `language_match`, `accessibility_query`, and `provider_quality`.
- Compact JSON responses with source resource IDs and refresh/version metadata.
- Local HTTP server and JSONL tool loop for agent integration experiments.
- Eval suite measuring recall@3, p95 latency, network leakage, unsupported-query behavior, and hallucinated-provider rate.
- Static dashboard, benchmark output, verifier, and demo pack export.

## Local workflow

```bash
uv sync --extra dev
uv run plan-net-tools init-demo --force
uv run plan-net-tools find-practitioner --specialty cardiology --zip-code 02451 --plan-id H1290 --language zh --wheelchair --window-days 7
uv run plan-net-tools run-suite
uv run plan-net-tools verify
uv run plan-net-tools dashboard
```

```bash
uv run plan-net-tools serve --host 127.0.0.1 --port 8787
```

## Review surfaces

- `outputs/summary.json` for headline metrics and gate status
- `outputs/reports.json` for per-case results
- `outputs/dashboard.html` for visual inspection
- `outputs/demo-pack.zip` or `outputs/demo_pack/` for portable review

## Quality checks

```bash
uv run ruff check .
uv run pytest -q
uv run plan-net-tools run-suite
uv run plan-net-tools benchmark --iterations 100
uv run plan-net-tools verify
```

## Repository hygiene

The `plan-net-agent-tools-local` public surface is source, tests, lockfile, and docs. It does not need credentials, browser state, customer records, or hosted services.
