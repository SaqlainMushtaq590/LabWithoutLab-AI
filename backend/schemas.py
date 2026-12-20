
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class MaterialInput(BaseModel):
    """A material available in the teacher's classroom."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid", allow_inf_nan=False
    )

    name: str = Field(min_length=2, description="Material name")

    quantity: float = Field(
        gt=0,
        description="Available quantity"
    )

    unit: str = Field(
        default="pieces",
        min_length=1
    )

    estimated_unit_cost_pkr: float = Field(
        default=0.0,
        ge=0.0,
        description="Teacher-provided estimated cost per unit in PKR"
    )


class ExperimentRequest(BaseModel):
    """Teacher's requirements for generating a science experiment."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid", allow_inf_nan=False
    )

    grade: int = Field(ge=5, le=10)

    subject: str = Field(min_length=2)

    topic: str = Field(min_length=3)

    materials: list[MaterialInput]

    budget: float = Field(ge=0)

    students: int = Field(gt=0)

    duration: int = Field(gt=0)

    safety_restrictions: list[str] = Field(default_factory=list)

    preferred_language: Literal["English", "Urdu"] = "English"
