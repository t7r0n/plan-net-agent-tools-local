from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from .engine import PlanNetTools


def create_app() -> FastAPI:
    app = FastAPI(title="Plan Net Agent Tools Local", version="0.1.0")
    tools = PlanNetTools()

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "providers": len(tools.all_providers())}

    @app.post("/tools/{tool_name}")
    def tool_call(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return tools.route_tool(tool_name, arguments).model_dump()

    @app.get("/tools")
    def manifest() -> dict[str, Any]:
        return {
            "tools": [
                "find_practitioner",
                "network_check",
                "accepts_new_patients",
                "next_available",
                "geo_search",
                "language_match",
                "accessibility_query",
                "provider_quality",
            ]
        }

    return app


app = create_app()
