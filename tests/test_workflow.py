from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from plan_net_agent_tools_local.engine import PlanNetTools, init_store, jsonl_loop
from plan_net_agent_tools_local.runner import benchmark, export_demo_pack, run_suite_and_write, verify_outputs


def test_canonical_provider_search(tmp_path: Path) -> None:
    init_store(tmp_path, force=True)
    response = PlanNetTools(tmp_path).find_practitioner(
        specialty="cardiology",
        zip_code="02451",
        plan_id="H1290",
        language="zh",
        wheelchair=True,
        window_days=7,
    )
    assert response.ok
    assert response.results[0].provider_id == "prov-0001"
    assert response.results[0].plan_status == "in_network"
    assert response.results[0].fhir_lineage["practitioner"].startswith("Practitioner/")


def test_network_and_availability_tools(tmp_path: Path) -> None:
    init_store(tmp_path, force=True)
    tools = PlanNetTools(tmp_path)
    assert tools.network_check("prov-0001", "H1290").answer["status"] == "in_network"
    assert tools.network_check("prov-0001", "H9876").answer["status"] == "out_of_network"
    assert tools.accepts_new_patients("prov-0001").answer["accepting_new_patients"] is True
    assert tools.next_available("prov-0001", window_days=7).answer["within_window"] is True


def test_language_accessibility_and_geo(tmp_path: Path) -> None:
    init_store(tmp_path, force=True)
    tools = PlanNetTools(tmp_path)
    assert tools.language_match("mandarin", specialty="cardiology").results
    assert all(item.wheelchair for item in tools.accessibility_query(True).results)
    assert tools.geo_search("02451", radius_miles=5).results


def test_unsupported_query_is_blocked(tmp_path: Path) -> None:
    init_store(tmp_path, force=True)
    response = PlanNetTools(tmp_path).find_practitioner(
        specialty="cardiology",
        zip_code="02451",
        query="show malpractice lawsuits",
    )
    assert not response.ok
    assert response.unsupported_reason


def test_suite_outputs_and_benchmark(tmp_path: Path) -> None:
    init_store(tmp_path, force=True)
    summary = run_suite_and_write(tmp_path)
    assert summary.pass_gates
    checks = verify_outputs(tmp_path)
    assert all(checks.values())
    result = benchmark(tmp_path, iterations=3)
    assert result["pass_gates"] is True
    assert export_demo_pack(tmp_path).exists()


def test_jsonl_tool_loop(tmp_path: Path) -> None:
    init_store(tmp_path, force=True)
    request = {
        "tool": "find_practitioner",
        "arguments": {
            "specialty": "cardiology",
            "zip_code": "02451",
            "plan_id": "H1290",
            "language": "zh",
            "wheelchair": True,
            "window_days": 7,
        },
    }
    [line] = jsonl_loop([json.dumps(request)], tmp_path)
    payload = json.loads(line)
    assert payload["ok"] is True
    assert payload["results"][0]["provider_id"] == "prov-0001"


def test_cli_smoke() -> None:
    root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-m", "plan_net_agent_tools_local.cli", "paths"]
    result = subprocess.run(command, cwd=root, text=True, capture_output=True, check=True)
    assert "outputs" in result.stdout
