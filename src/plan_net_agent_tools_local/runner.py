from __future__ import annotations

import json
import time
import zipfile
from pathlib import Path

import duckdb

from .dashboard import render_dashboard
from .engine import PlanNetTools, data_path
from .models import SuiteSummary, project_root


def output_dir(root: Path | None = None) -> Path:
    path = (root or project_root()) / "outputs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_suite_and_write(root: Path | None = None) -> SuiteSummary:
    tools = PlanNetTools(root)
    summary, details = tools.run_suite()
    out = output_dir(root)
    (out / "summary.json").write_text(summary.model_dump_json(indent=2), encoding="utf-8")
    (out / "eval_details.json").write_text(json.dumps(details, indent=2), encoding="utf-8")
    (out / "dashboard.html").write_text(render_dashboard(summary, details), encoding="utf-8")
    (out / "report.md").write_text(_report(summary), encoding="utf-8")
    _write_run_store(root, summary)
    return summary


def _write_run_store(root: Path | None, summary: SuiteSummary) -> None:
    runs = (root or project_root()) / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(runs / "plan_net_runs.duckdb"))
    con.execute(
        """
        create table if not exists runs (
            created_at double,
            provider_count integer,
            recall_at_3 double,
            p95_latency_ms integer,
            pass_gates boolean
        )
        """
    )
    con.execute(
        "insert into runs values (?, ?, ?, ?, ?)",
        [time.time(), summary.provider_count, summary.recall_at_3, summary.p95_latency_ms, summary.pass_gates],
    )
    con.close()


def _report(summary: SuiteSummary) -> str:
    status = "PASS" if summary.pass_gates else "FAIL"
    return f"""# Plan Net Agent Tools Local Report

- Providers: {summary.provider_count}
- Eval cases: {summary.eval_cases}
- Recall@3: {summary.recall_at_3:.2f}
- P95 latency: {summary.p95_latency_ms} ms
- Hallucinated provider rate: {summary.hallucinated_provider_rate:.2f}
- Network leakage count: {summary.network_leakage_count}
- Unsupported queries blocked: {summary.unsupported_blocked}/{summary.unsupported_queries}
- Status: {status}
"""


def verify_outputs(root: Path | None = None) -> dict[str, bool]:
    root = root or project_root()
    out = output_dir(root)
    checks = {
        "store_exists": data_path(root).exists(),
        "summary_exists": (out / "summary.json").exists(),
        "details_exists": (out / "eval_details.json").exists(),
        "dashboard_exists": (out / "dashboard.html").exists(),
        "report_exists": (out / "report.md").exists(),
    }
    if checks["summary_exists"]:
        summary = SuiteSummary.model_validate_json((out / "summary.json").read_text(encoding="utf-8"))
        checks.update(
            {
                "recall_gate": summary.recall_at_3 >= 0.9,
                "latency_gate": summary.p95_latency_ms < 200,
                "hallucination_gate": summary.hallucinated_provider_rate == 0,
                "network_gate": summary.network_leakage_count == 0,
                "unsupported_gate": summary.unsupported_blocked == summary.unsupported_queries,
                "pass_gates": summary.pass_gates,
            }
        )
    return checks


def benchmark(root: Path | None = None, *, iterations: int = 100) -> dict[str, float | int | bool]:
    min_recall = 1.0
    max_latency = 0
    all_pass = True
    for _ in range(iterations):
        summary, _details = PlanNetTools(root).run_suite()
        min_recall = min(min_recall, summary.recall_at_3)
        max_latency = max(max_latency, summary.p95_latency_ms)
        all_pass = all_pass and summary.pass_gates
    result = {
        "iterations": iterations,
        "min_recall_at_3": min_recall,
        "max_p95_latency_ms": max_latency,
        "pass_gates": all_pass,
    }
    out = output_dir(root)
    (out / "benchmark.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def export_demo_pack(root: Path | None = None) -> Path:
    root = root or project_root()
    out = output_dir(root)
    if not (out / "summary.json").exists():
        run_suite_and_write(root)
    archive = out / "demo-pack.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in ("summary.json", "eval_details.json", "dashboard.html", "report.md", "benchmark.json"):
            path = out / name
            if path.exists():
                zf.write(path, arcname=name)
    return archive
