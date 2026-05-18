from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


class Provider(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider_id: str
    npi: str
    name: str
    specialty: str
    organization: str
    location_name: str
    address: str
    city: str
    state: str
    zip_code: str
    county: str
    lat: float
    lon: float
    phone: str
    plan_ids: tuple[str, ...]
    languages: tuple[str, ...]
    wheelchair: bool
    accepting_new_patients: bool
    next_available_days: int
    quality_score: float = Field(ge=0, le=1)
    source_endpoint: str
    practitioner_resource_id: str
    role_resource_id: str
    organization_resource_id: str
    location_resource_id: str
    version: str


class ProviderResult(BaseModel):
    provider_id: str
    name: str
    specialty: str
    plan_status: str
    distance_miles: float | None
    phone: str
    next_available_days: int
    accepting_new_patients: bool
    languages: list[str]
    wheelchair: bool
    quality_score: float
    rank_score: float
    fhir_lineage: dict[str, str]


class ToolResponse(BaseModel):
    tool: str
    ok: bool
    results: list[ProviderResult] = Field(default_factory=list)
    answer: dict[str, object] = Field(default_factory=dict)
    error: str | None = None
    unsupported_reason: str | None = None
    metrics: dict[str, float | int | str | bool] = Field(default_factory=dict)


class EvalCase(BaseModel):
    case_id: str
    specialty: str
    zip_code: str
    plan_id: str
    expected_provider_id: str
    language: str | None = None
    wheelchair: bool = False
    window_days: int = 14


class SuiteSummary(BaseModel):
    provider_count: int
    eval_cases: int
    recall_at_3: float
    p95_latency_ms: int
    hallucinated_provider_rate: float
    network_leakage_count: int
    unsupported_queries: int
    unsupported_blocked: int
    pass_gates: bool
