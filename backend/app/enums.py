"""Domain enums and static reference data."""
from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    CITIZEN = "citizen"
    OFFICER = "officer"


class Language(StrEnum):
    EN = "en"
    HI = "hi"
    MR = "mr"


class Category(StrEnum):
    POTHOLE = "pothole"
    GARBAGE = "garbage_overflow"
    STREETLIGHT = "streetlight_outage"
    WATERLOGGING = "waterlogging"
    WATER_LEAK = "water_leakage"
    SEWAGE = "sewage_overflow"
    DAMAGED_INFRA = "damaged_infrastructure"
    OTHER = "other"


class Status(StrEnum):
    SUBMITTED = "submitted"
    ACKNOWLEDGED = "acknowledged"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"


class Hazard(StrEnum):
    TRAFFIC = "traffic_accident_risk"
    PEDESTRIAN = "pedestrian_injury_risk"
    HEALTH = "health_hazard"
    ELECTRICAL = "electrical_hazard"
    FLOODING = "flooding_risk"
    ENVIRONMENTAL = "environmental_damage"
    STRUCTURAL = "structural_failure"
    ACCESSIBILITY = "blocked_access"


class LocationTag(StrEnum):
    HOSPITAL = "hospital"
    SCHOOL = "school"
    MAIN_ROAD = "main_road"
    CROWDED = "crowded_area"
    RESIDENTIAL = "residential"


class Provenance(StrEnum):
    LIVE_AI = "live_ai"
    MOCK_AI = "mock_ai"
    DEMO_SEED = "demo_seed"
    NONE = "none"


class Source(StrEnum):
    AI = "ai"
    CITIZEN = "citizen"
    OFFICER = "officer"
    DEFAULT = "default"
    DEMO_SEED = "demo_seed"


class PriorityLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Visibility(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"


OPEN_STATUSES = frozenset(
    {Status.SUBMITTED, Status.ACKNOWLEDGED, Status.ASSIGNED, Status.IN_PROGRESS}
)

# status -> statuses an officer may move it to via the status endpoint
STATUS_TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.SUBMITTED: frozenset({Status.ACKNOWLEDGED, Status.ASSIGNED, Status.REJECTED}),
    Status.ACKNOWLEDGED: frozenset({Status.ASSIGNED, Status.IN_PROGRESS, Status.REJECTED}),
    Status.ASSIGNED: frozenset({Status.ACKNOWLEDGED, Status.IN_PROGRESS, Status.RESOLVED, Status.REJECTED}),
    Status.IN_PROGRESS: frozenset({Status.ASSIGNED, Status.RESOLVED}),
    Status.RESOLVED: frozenset({Status.IN_PROGRESS}),
    Status.REJECTED: frozenset({Status.SUBMITTED}),
    Status.DUPLICATE: frozenset(),
}

DEPARTMENTS: list[dict[str, str]] = [
    {"code": "roads", "name": "Roads & Infrastructure"},
    {"code": "waste", "name": "Solid Waste Management"},
    {"code": "lighting", "name": "Street Lighting"},
    {"code": "drainage", "name": "Storm Water & Drainage"},
    {"code": "water", "name": "Water Supply"},
    {"code": "general", "name": "General Grievance Cell"},
]

CATEGORY_DEPARTMENT: dict[Category, str] = {
    Category.POTHOLE: "roads",
    Category.DAMAGED_INFRA: "roads",
    Category.GARBAGE: "waste",
    Category.STREETLIGHT: "lighting",
    Category.WATERLOGGING: "drainage",
    Category.SEWAGE: "drainage",
    Category.WATER_LEAK: "water",
    Category.OTHER: "general",
}

CATEGORY_LABELS: dict[Category, str] = {
    Category.POTHOLE: "Pothole / damaged road",
    Category.GARBAGE: "Garbage overflow",
    Category.STREETLIGHT: "Streetlight not working",
    Category.WATERLOGGING: "Waterlogging",
    Category.WATER_LEAK: "Water pipe leakage",
    Category.SEWAGE: "Sewage / drain overflow",
    Category.DAMAGED_INFRA: "Damaged footpath or street furniture",
    Category.OTHER: "Other civic issue",
}

# SLA target in hours, by severity (rule-based, shown as a deadline — not an AI output)
SLA_HOURS: dict[int, int] = {5: 24, 4: 48, 3: 120, 2: 240, 1: 360}
