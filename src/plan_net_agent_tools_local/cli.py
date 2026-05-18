from __future__ import annotations

import json
import sys
from typing import Annotated

import typer
import uvicorn
from rich.console import Console

from .engine import PlanNetTools, init_store, jsonl_loop
from .models import project_root
from .runner import benchmark as run_benchmark
from .runner import export_demo_pack, output_dir, run_suite_and_write, verify_outputs

app = typer.Typer(no_args_is_help=True)
console = Console()


@app.command()
def init_demo(force: bool = False) -> None:
    """Create the deterministic local provider-directory store."""
    result = init_store(project_root(), force=force)
    console.print_json(json.dumps(result))


@app.command()
def find_practitioner(
    specialty: Annotated[str, typer.Option("--specialty")],
    zip_code: Annotated[str, typer.Option("--zip-code")],
    plan_id: Annotated[str | None, typer.Option("--plan-id")] = None,
    language: str | None = None,
    wheelchair: bool = False,
    radius_miles: float = 10,
    window_days: int = 14,
    limit: int = 3,
) -> None:
    response = PlanNetTools().find_practitioner(
        specialty=specialty,
        zip_code=zip_code,
        plan_id=plan_id,
        language=language,
        wheelchair=wheelchair,
        radius_miles=radius_miles,
        window_days=window_days,
        limit=limit,
    )
    console.print_json(response.model_dump_json())


@app.command()
def network_check(provider_id: str, plan_id: str) -> None:
    console.print_json(PlanNetTools().network_check(provider_id, plan_id).model_dump_json())


@app.command()
def accepts_new_patients(provider_id: str) -> None:
    console.print_json(PlanNetTools().accepts_new_patients(provider_id).model_dump_json())


@app.command()
def next_available(provider_id: str, window_days: int = 14) -> None:
    console.print_json(PlanNetTools().next_available(provider_id, window_days).model_dump_json())


@app.command()
def geo_search(zip_code: Annotated[str, typer.Option("--zip-code")], radius_miles: float = 5) -> None:
    console.print_json(PlanNetTools().geo_search(zip_code, radius_miles).model_dump_json())


@app.command()
def language_match(language: str, specialty: str | None = None) -> None:
    console.print_json(PlanNetTools().language_match(language, specialty).model_dump_json())


@app.command()
def accessibility_query(wheelchair: bool = True) -> None:
    console.print_json(PlanNetTools().accessibility_query(wheelchair).model_dump_json())


@app.command()
def provider_quality(provider_id: str) -> None:
    console.print_json(PlanNetTools().provider_quality(provider_id).model_dump_json())


@app.command()
def run_suite() -> None:
    summary = run_suite_and_write(project_root())
    console.print_json(summary.model_dump_json())


@app.command()
def dashboard() -> None:
    summary = run_suite_and_write(project_root())
    path = output_dir(project_root()) / "dashboard.html"
    console.print_json(json.dumps({"dashboard": str(path), "pass_gates": summary.pass_gates}))


@app.command()
def verify() -> None:
    checks = verify_outputs(project_root())
    console.print_json(json.dumps(checks))
    if not all(checks.values()):
        raise typer.Exit(1)


@app.command()
def benchmark(iterations: int = 100) -> None:
    console.print_json(json.dumps(run_benchmark(project_root(), iterations=iterations)))


@app.command(name="export-demo-pack")
def export_demo_pack_command() -> None:
    """Export dashboard/report/eval artifacts as a zip."""
    path = export_demo_pack(project_root())
    console.print_json(json.dumps({"demo_pack": str(path)}))


@app.command(name="tool-loop")
def tool_loop() -> None:
    for line in jsonl_loop(sys.stdin, project_root()):
        print(line)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8787) -> None:
    """Run the local HTTP tool server."""
    uvicorn.run("plan_net_agent_tools_local.server:app", host=host, port=port, reload=False)


@app.command()
def paths() -> None:
    root = project_root()
    console.print_json(
        json.dumps(
            {
                "root": str(root),
                "data": str(root / "data"),
                "outputs": str(root / "outputs"),
                "runs": str(root / "runs"),
            }
        )
    )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
