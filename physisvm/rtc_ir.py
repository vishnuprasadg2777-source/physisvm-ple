from typing import Literal, Optional
from pydantic import BaseModel, Field


class PhysicalQuantity(BaseModel):
    name: str
    value: float
    unit: str
    source_file: str
    source_locator: str


class RegimeConstraint(BaseModel):
    constraint_id: str
    domain: Literal["structural", "civil", "electrical", "mechanical", "cost", "schema"]
    expression: str
    limit_value: float
    unit: str
    comparator: Literal["<=", ">=", "==", "within_tol"]
    code_reference: Optional[str] = None
    severity: Literal["HARD_SAFETY", "HARD_FEASIBILITY", "DELIVERABLE_SCHEMA"] = "HARD_SAFETY"


class RTCIRSpec(BaseModel):
    task_id: str
    discipline: str = "general"
    file_count: int = 0
    files_indexed: list[str] = Field(default_factory=list)
    extracted_quantities: list[PhysicalQuantity] = Field(default_factory=list)
    constraints: list[RegimeConstraint] = Field(default_factory=list)
    required_deliverables: list[str] = Field(default_factory=list)
    file_manifest_hash: str = ""
