from __future__ import annotations

import random

from .models import EvalCase, Provider

SOURCE_ENDPOINT = "local://synthetic-plan-net-r4"
VERSION = "2026.05.local"

ZIP_CENTERS: dict[str, tuple[str, str, float, float]] = {
    "02451": ("Waltham", "MA", 42.3972, -71.2518),
    "02148": ("Malden", "MA", 42.4251, -71.0662),
    "01608": ("Worcester", "MA", 42.2626, -71.8023),
    "02139": ("Cambridge", "MA", 42.3647, -71.1042),
    "10001": ("New York", "NY", 40.7506, -73.9972),
    "94105": ("San Francisco", "CA", 37.7897, -122.3942),
}

SPECIALTIES = (
    "cardiology",
    "endocrinology",
    "primary care",
    "urgent care",
    "neurology",
    "orthopedics",
    "ophthalmology",
    "dermatology",
)

PLANS = ("H1290", "H5216", "H9876", "MA-PPO-1", "MA-HMO-2")
LANGUAGE_SETS = (
    ("en",),
    ("en", "es"),
    ("en", "zh-Hans"),
    ("en", "zh-CN", "yue"),
    ("en", "pt"),
    ("en", "vi"),
    ("en", "ar"),
)


def _phone(idx: int) -> str:
    return f"555-01{idx % 90:02d}-{1000 + idx:04d}"[-12:]


def _provider(
    idx: int,
    *,
    specialty: str,
    zip_code: str,
    plan_ids: tuple[str, ...],
    languages: tuple[str, ...],
    wheelchair: bool,
    accepting: bool,
    next_days: int,
    quality: float,
) -> Provider:
    city, state, lat, lon = ZIP_CENTERS[zip_code]
    jitter = (idx % 17) * 0.006
    name_roots = (
        "Avery Chen",
        "Maya Patel",
        "Samuel Lee",
        "Nora Alvarez",
        "Jonah Brooks",
        "Priya Menon",
        "Elena Rossi",
        "Marcus Green",
    )
    org_roots = ("Harbor", "Summit", "Cedar", "Northstar", "Riverbend", "Evergreen")
    name = f"Dr. {name_roots[idx % len(name_roots)]} {idx}"
    org = f"{org_roots[idx % len(org_roots)]} Care Group"
    return Provider(
        provider_id=f"prov-{idx:04d}",
        npi=f"19988{idx:05d}",
        name=name,
        specialty=specialty,
        organization=org,
        location_name=f"{org} {city}",
        address=f"{100 + idx % 800} Main Street",
        city=city,
        state=state,
        zip_code=zip_code,
        county=f"{city} County",
        lat=lat + jitter,
        lon=lon - jitter,
        phone=_phone(idx),
        plan_ids=plan_ids,
        languages=languages,
        wheelchair=wheelchair,
        accepting_new_patients=accepting,
        next_available_days=next_days,
        quality_score=quality,
        source_endpoint=SOURCE_ENDPOINT,
        practitioner_resource_id=f"Practitioner/pr-{idx:04d}",
        role_resource_id=f"PractitionerRole/role-{idx:04d}",
        organization_resource_id=f"Organization/org-{idx % 47:03d}",
        location_resource_id=f"Location/loc-{idx:04d}",
        version=VERSION,
    )


def providers() -> list[Provider]:
    rng = random.Random(20260518)
    rows: list[Provider] = [
        _provider(
            1,
            specialty="cardiology",
            zip_code="02451",
            plan_ids=("H1290", "MA-PPO-1"),
            languages=("en", "zh-Hans", "zh-CN"),
            wheelchair=True,
            accepting=True,
            next_days=3,
            quality=0.96,
        ),
        _provider(
            2,
            specialty="endocrinology",
            zip_code="02148",
            plan_ids=("H1290", "H5216"),
            languages=("en", "zh-CN", "yue"),
            wheelchair=True,
            accepting=True,
            next_days=5,
            quality=0.94,
        ),
        _provider(
            3,
            specialty="urgent care",
            zip_code="01608",
            plan_ids=("H1290", "MA-HMO-2"),
            languages=("en", "es"),
            wheelchair=True,
            accepting=True,
            next_days=1,
            quality=0.91,
        ),
    ]
    idx = 4
    for zip_code in ZIP_CENTERS:
        for specialty in SPECIALTIES:
            for offset in range(18):
                plan_sample = tuple(sorted(rng.sample(PLANS, k=2 + (offset % 2))))
                lang = LANGUAGE_SETS[(idx + offset) % len(LANGUAGE_SETS)]
                rows.append(
                    _provider(
                        idx,
                        specialty=specialty,
                        zip_code=zip_code,
                        plan_ids=plan_sample,
                        languages=lang,
                        wheelchair=(idx % 3 != 0),
                        accepting=(idx % 5 != 0),
                        next_days=1 + (idx * 7) % 35,
                        quality=round(0.62 + ((idx * 13) % 35) / 100, 2),
                    )
                )
                idx += 1
    return rows


def eval_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id="canonical-cardiology-waltham",
            specialty="cardiology",
            zip_code="02451",
            plan_id="H1290",
            language="zh",
            wheelchair=True,
            window_days=7,
            expected_provider_id="prov-0001",
        ),
        EvalCase(
            case_id="mandarin-endo-malden",
            specialty="endocrinology",
            zip_code="02148",
            plan_id="H1290",
            language="zh-CN",
            wheelchair=True,
            window_days=10,
            expected_provider_id="prov-0002",
        ),
        EvalCase(
            case_id="urgent-care-worcester",
            specialty="urgent care",
            zip_code="01608",
            plan_id="H1290",
            language="es",
            wheelchair=True,
            window_days=3,
            expected_provider_id="prov-0003",
        ),
    ]
