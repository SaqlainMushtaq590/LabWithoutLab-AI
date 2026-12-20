from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from decimal import Decimal

from core.materials import EXTRA, TOPIC_NEEDS

MATERIALS = {
    "plastic_bottles": "Clean flexible plastic bottles",
    "balloons": "Balloons",
    "cups": "Small clear plastic cups",
    "bowls": "Larger plastic bowls",
    "water_ml": "Clean water (mL)",
    "paper_towels": "Paper towels",
    "wood_blocks": "Smooth untreated wood blocks",
    "stones": "Smooth stones",
    "magnets": "Large intact classroom magnets",
    "paper_clips": "Steel paper clips",
    "pencils": "Pencils",
    **{key: values[0] for key, values in EXTRA.items()},
}

TOPICS = ["Air pressure", "Density and buoyancy", "Magnetism"]

class TeacherRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    grade: int = Field(ge=5, le=10)
    topic: Literal["Air pressure", "Density and buoyancy", "Magnetism"]
    students: int = Field(ge=1, le=120)
    duration: int = Field(ge=10, le=120)
    budget: int = Field(ge=0, le=100000)
    materials: dict[str, int] = Field(default_factory=dict)
    prices: dict[str, Decimal] = Field(default_factory=dict)
    restrictions: list[Literal["latex", "water", "magnets"]] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_inventory(self):
        for name, quantity in self.materials.items():
            if name not in MATERIALS or not 0 <= quantity <= 100000:
                raise ValueError("Unknown material or invalid quantity.")
        for name, price in self.prices.items():
            if name not in MATERIALS or name == "water_ml" or not price.is_finite() or not 0 <= price <= 100000:
                raise ValueError("Invalid confirmed unit price.")
        return self

class DesignRequest(TeacherRequest):
    topic: str
    arrangement: Literal["demo", "groups"] = "demo"

    @model_validator(mode="after")
    def check_topic(self):
        if self.topic not in TOPIC_NEEDS:
            raise ValueError("Choose a supported science topic.")
        return self


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=3, max_length=250)
    answer: str = Field(min_length=1, max_length=350)

class Worksheet(BaseModel):
    questions: list[Question] = Field(min_length=3, max_length=5)
