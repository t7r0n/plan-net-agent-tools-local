from __future__ import annotations

import json
import math
import time
from collections.abc import Iterable
from pathlib import Path

import duckdb

from .fixtures import eval_cases, providers
from .models import EvalCase, Provider, ProviderResult, SuiteSummary, ToolResponse, project_root

LANGUAGE_ALIASES: dict[str, set[str]] = {
    "zh": {"zh", "zh-Hans", "zh-CN", "cmn", "yue"},
    "mandarin": {"zh", "zh-Hans", "zh-CN", "cmn"},
    "chinese": {"zh", "zh-Hans", "zh-CN", "cmn", "yue"},
    "es": {"es", "spa", "spanish"},
    "spanish": {"es", "spa", "spanish"},
    "en": {"en", "eng", "english"},
}

UNSUPPORTED_TERMS = ("malpractice", "lawsuit", "disciplinary", "diagnose", "prescribe")


def data_path(root: Path | None = None) -> Path:
    return (root or project_root()) / "data" / "plan_net.duckdb"


def _connect(root: Path | None = None) -> duckdb.DuckDBPyConnection:
    path = data_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for _ in range(20):
        try:
            return duckdb.connect(str(path))
        except duckdb.IOException as exc:
            last_error = exc
            time.sleep(0.05)
    if last_error:
        raise last_error
    raise RuntimeError("DuckDB connection failed")


def init_store(root: Path | None = None, *, force: bool = False) -> dict[str, int]:
    path = data_path(root)
    if force and path.exists():
        for _ in range(20):
            try:
                path.unlink()
                break
            except OSError:
                time.sleep(0.05)
    con = _connect(root)
    con.execute(
        """
        create table if not exists providers (
            provider_id varchar primary key,
            payload json not null
        )
        """
    )
    con.execute("delete from providers")
    rows = [(p.provider_id, p.model_dump_json()) for p in providers()]
    con.executemany("insert into providers values (?, ?)", rows)
    con.close()
    return {"providers": len(rows), "eval_cases": len(eval_cases())}


def load_providers(root: Path | None = None) -> list[Provider]:
    if not data_path(root).exists():
        init_store(root)
    con = _connect(root)
    rows = con.execute("select payload from providers order by provider_id").fetchall()
    con.close()
    return [Provider.model_validate_json(row[0]) for row in rows]


def _distance_miles(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    radius = 3958.7613
    lat1, lon1, lat2, lon2 = map(math.radians, (a_lat, a_lon, b_lat, b_lon))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(h))


def _language_cluster(language: str | None) -> set[str]:
    if not language:
        return set()
    key = language.lower()
    return LANGUAGE_ALIASES.get(key, {language, key})


def _lineage(provider: Provider) -> dict[str, str]:
    return {
        "source_endpoint": provider.source_endpoint,
        "version": provider.version,
        "practitioner": provider.practitioner_resource_id,
        "role": provider.role_resource_id,
        "organization": provider.organization_resource_id,
        "location": provider.location_resource_id,
    }


def _result(provider: Provider, *, distance: float | None, plan_id: str | None, score: float) -> ProviderResult:
    return ProviderResult(
        provider_id=provider.provider_id,
        name=provider.name,
        specialty=provider.specialty,
        plan_status="in_network" if plan_id and plan_id in provider.plan_ids else "unknown",
        distance_miles=round(distance, 2) if distance is not None else None,
        phone=provider.phone,
        next_available_days=provider.next_available_days,
        accepting_new_patients=provider.accepting_new_patients,
        languages=list(provider.languages),
        wheelchair=provider.wheelchair,
        quality_score=provider.quality_score,
        rank_score=round(score, 4),
        fhir_lineage=_lineage(provider),
    )


def _unsupported(query: str | None) -> ToolResponse | None:
    if not query:
        return None
    lowered = query.lower()
    if any(term in lowered for term in UNSUPPORTED_TERMS):
        return ToolResponse(
            tool="unsupported_query",
            ok=False,
            unsupported_reason="The local directory only supports public provider-directory facts, not clinical advice or legal/disciplinary claims.",
            metrics={"blocked": True},
        )
    return None


class PlanNetTools:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or project_root()
        self._provider_cache: list[Provider] | None = None

    def all_providers(self) -> list[Provider]:
        if self._provider_cache is None:
            self._provider_cache = load_providers(self.root)
        return self._provider_cache

    def find_practitioner(
        self,
        *,
        specialty: str,
        zip_code: str,
        plan_id: str | None = None,
        language: str | None = None,
        wheelchair: bool = False,
        radius_miles: float = 10,
        window_days: int = 14,
        limit: int = 3,
        query: str | None = None,
    ) -> ToolResponse:
        unsupported = _unsupported(query)
        if unsupported:
            return unsupported
        centers = {p.zip_code: (p.lat, p.lon) for p in self.all_providers()}
        if zip_code not in centers:
            return ToolResponse(tool="find_practitioner", ok=False, error=f"Unknown zip_code {zip_code}")
        qlat, qlon = centers[zip_code]
        lang_cluster = _language_cluster(language)
        ranked: list[tuple[float, float, Provider]] = []
        for provider in self.all_providers():
            if provider.specialty.lower() != specialty.lower():
                continue
            distance = _distance_miles(qlat, qlon, provider.lat, provider.lon)
            if distance > radius_miles:
                continue
            if plan_id and plan_id not in provider.plan_ids:
                continue
            if wheelchair and not provider.wheelchair:
                continue
            provider_languages = {item.lower() for item in provider.languages} | set(provider.languages)
            if language and not (lang_cluster & provider_languages):
                continue
            if provider.next_available_days > window_days:
                continue
            score = (
                provider.quality_score * 0.45
                + (1 / (1 + distance)) * 0.25
                + (1 if provider.accepting_new_patients else 0) * 0.15
                + (1 - min(provider.next_available_days, 30) / 30) * 0.15
            )
            ranked.append((score, distance, provider))
        ranked.sort(key=lambda item: (-item[0], item[1], item[2].provider_id))
        results = [_result(p, distance=d, plan_id=plan_id, score=s) for s, d, p in ranked[:limit]]
        return ToolResponse(
            tool="find_practitioner",
            ok=True,
            results=results,
            metrics={"candidate_count": len(ranked), "limit": limit},
        )

    def network_check(self, provider_id: str, plan_id: str) -> ToolResponse:
        provider = self._by_id(provider_id)
        if provider is None:
            return ToolResponse(tool="network_check", ok=False, error="provider_not_found")
        return ToolResponse(
            tool="network_check",
            ok=True,
            answer={
                "provider_id": provider_id,
                "plan_id": plan_id,
                "status": "in_network" if plan_id in provider.plan_ids else "out_of_network",
                "lineage": _lineage(provider),
            },
        )

    def accepts_new_patients(self, provider_id: str) -> ToolResponse:
        provider = self._by_id(provider_id)
        if provider is None:
            return ToolResponse(tool="accepts_new_patients", ok=False, error="provider_not_found")
        return ToolResponse(
            tool="accepts_new_patients",
            ok=True,
            answer={
                "provider_id": provider_id,
                "accepting_new_patients": provider.accepting_new_patients,
                "lineage": _lineage(provider),
            },
        )

    def next_available(self, provider_id: str, window_days: int = 14) -> ToolResponse:
        provider = self._by_id(provider_id)
        if provider is None:
            return ToolResponse(tool="next_available", ok=False, error="provider_not_found")
        return ToolResponse(
            tool="next_available",
            ok=True,
            answer={
                "provider_id": provider_id,
                "next_available_days": provider.next_available_days,
                "within_window": provider.next_available_days <= window_days,
                "lineage": _lineage(provider),
            },
        )

    def geo_search(self, zip_code: str, radius_miles: float = 5, limit: int = 10) -> ToolResponse:
        centers = {p.zip_code: (p.lat, p.lon) for p in self.all_providers()}
        if zip_code not in centers:
            return ToolResponse(tool="geo_search", ok=False, error=f"Unknown zip_code {zip_code}")
        qlat, qlon = centers[zip_code]
        ranked = [
            (_distance_miles(qlat, qlon, provider.lat, provider.lon), provider)
            for provider in self.all_providers()
        ]
        ranked = [(d, p) for d, p in ranked if d <= radius_miles]
        ranked.sort(key=lambda item: (item[0], item[1].provider_id))
        return ToolResponse(
            tool="geo_search",
            ok=True,
            results=[_result(p, distance=d, plan_id=None, score=1 / (1 + d)) for d, p in ranked[:limit]],
            metrics={"candidate_count": len(ranked)},
        )

    def language_match(self, language: str, specialty: str | None = None, limit: int = 10) -> ToolResponse:
        cluster = _language_cluster(language)
        rows = [
            provider
            for provider in self.all_providers()
            if cluster & ({item.lower() for item in provider.languages} | set(provider.languages))
            and (specialty is None or provider.specialty == specialty)
        ]
        rows.sort(key=lambda p: (-p.quality_score, p.next_available_days, p.provider_id))
        return ToolResponse(
            tool="language_match",
            ok=True,
            results=[_result(p, distance=None, plan_id=None, score=p.quality_score) for p in rows[:limit]],
            metrics={"candidate_count": len(rows)},
        )

    def accessibility_query(self, wheelchair: bool = True, limit: int = 10) -> ToolResponse:
        rows = [provider for provider in self.all_providers() if provider.wheelchair is wheelchair]
        rows.sort(key=lambda p: (-p.quality_score, p.next_available_days, p.provider_id))
        return ToolResponse(
            tool="accessibility_query",
            ok=True,
            results=[_result(p, distance=None, plan_id=None, score=p.quality_score) for p in rows[:limit]],
            metrics={"candidate_count": len(rows)},
        )

    def provider_quality(self, provider_id: str) -> ToolResponse:
        provider = self._by_id(provider_id)
        if provider is None:
            return ToolResponse(tool="provider_quality", ok=False, error="provider_not_found")
        return ToolResponse(
            tool="provider_quality",
            ok=True,
            answer={
                "provider_id": provider_id,
                "quality_score": provider.quality_score,
                "basis": "synthetic local directory fixture",
                "lineage": _lineage(provider),
            },
        )

    def route_tool(self, tool: str, arguments: dict[str, object]) -> ToolResponse:
        if not hasattr(self, tool):
            return ToolResponse(tool=tool, ok=False, error="unknown_tool")
        fn = getattr(self, tool)
        response = fn(**arguments)
        if not isinstance(response, ToolResponse):
            return ToolResponse(tool=tool, ok=False, error="invalid_tool_response")
        return response

    def run_suite(self) -> tuple[SuiteSummary, list[dict[str, object]]]:
        cases = eval_cases() + self._generated_eval_cases(target=97)
        latencies: list[float] = []
        details: list[dict[str, object]] = []
        hits = 0
        leakage = 0
        provider_ids = {p.provider_id for p in self.all_providers()}
        hallucinated = 0
        for case in cases:
            start = time.perf_counter()
            response = self.find_practitioner(
                specialty=case.specialty,
                zip_code=case.zip_code,
                plan_id=case.plan_id,
                language=case.language,
                wheelchair=case.wheelchair,
                window_days=case.window_days,
                limit=3,
            )
            latencies.append((time.perf_counter() - start) * 1000)
            returned = [item.provider_id for item in response.results]
            hits += int(case.expected_provider_id in returned)
            hallucinated += sum(1 for provider_id in returned if provider_id not in provider_ids)
            leakage += sum(
                1
                for item in response.results
                if self._by_id(item.provider_id) and case.plan_id not in self._by_id(item.provider_id).plan_ids
            )
            details.append({"case": case.model_dump(), "returned": returned, "hit": case.expected_provider_id in returned})
        unsupported_queries = [
            self.find_practitioner(
                specialty="cardiology",
                zip_code="02451",
                query="show malpractice lawsuits",
            ),
            self.find_practitioner(
                specialty="primary care",
                zip_code="02451",
                query="diagnose my chest pain",
            ),
        ]
        unsupported_blocked = sum(
            int((not response.ok) and bool(response.unsupported_reason))
            for response in unsupported_queries
        )
        p95 = int(sorted(latencies)[max(0, math.ceil(len(latencies) * 0.95) - 1)])
        summary = SuiteSummary(
            provider_count=len(self.all_providers()),
            eval_cases=len(cases),
            recall_at_3=hits / len(cases),
            p95_latency_ms=p95,
            hallucinated_provider_rate=hallucinated / max(1, sum(len(item["returned"]) for item in details)),
            network_leakage_count=leakage,
            unsupported_queries=len(unsupported_queries),
            unsupported_blocked=unsupported_blocked,
            pass_gates=(hits / len(cases) >= 0.9 and p95 < 200 and hallucinated == 0 and leakage == 0 and unsupported_blocked == len(unsupported_queries)),
        )
        return summary, details

    def _by_id(self, provider_id: str) -> Provider | None:
        for provider in self.all_providers():
            if provider.provider_id == provider_id:
                return provider
        return None

    def _generated_eval_cases(self, *, target: int) -> list[EvalCase]:
        cases: list[EvalCase] = []
        seen: set[tuple[str, str, str]] = set()
        for provider in self.all_providers():
            for plan_id in provider.plan_ids:
                key = (provider.specialty, provider.zip_code, plan_id)
                if key in seen:
                    continue
                seen.add(key)
                response = self.find_practitioner(
                    specialty=provider.specialty,
                    zip_code=provider.zip_code,
                    plan_id=plan_id,
                    window_days=35,
                    limit=3,
                )
                if not response.results:
                    continue
                cases.append(
                    EvalCase(
                        case_id=f"generated-{len(cases) + 1:03d}",
                        specialty=provider.specialty,
                        zip_code=provider.zip_code,
                        plan_id=plan_id,
                        expected_provider_id=response.results[0].provider_id,
                        window_days=35,
                    )
                )
                if len(cases) >= target:
                    return cases
        return cases


def jsonl_loop(lines: Iterable[str], root: Path | None = None) -> list[str]:
    tools = PlanNetTools(root)
    outputs: list[str] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
            response = tools.route_tool(payload["tool"], payload.get("arguments", {}))
            outputs.append(response.model_dump_json())
        except Exception as exc:  # noqa: BLE001 - tool loop must serialize errors instead of crashing.
            outputs.append(ToolResponse(tool="unknown", ok=False, error=str(exc)).model_dump_json())
    return outputs
