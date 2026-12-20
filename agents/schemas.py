from typing import List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


# ---------- INPUT ----------
class PurchasePrice(BaseModel):
    name: str
    unit: str
    price: float = Field(ge=0, allow_inf_nan=False)


class MaterialItem(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)
    name: str
    quantity: str
    estimated_unit_cost_pkr: float = Field(default=0.0, ge=0.0)


class TeacherRequest(BaseModel):
    grade_level: str = Field(..., description="e.g., Grade 7")
    subject: str = Field(..., description="e.g., Physics, Chemistry, Biology")
    topic: str = Field(..., description="Learning objective or topic")
    available_materials: List[MaterialItem] = Field(default_factory=list)
    max_budget_pkr: float = Field(..., ge=0.0)
    num_students: int = Field(..., ge=1)
    duration_minutes: int = Field(..., ge=10)
    purchase_prices: Optional[List[PurchasePrice]] = None
    safety_restrictions: List[str] = Field(default_factory=list)
    preferred_language: Literal["English", "Urdu"] = "English"


# ---------- AGENT OUTPUT SCHEMAS ----------
class ResourceAnalysis(BaseModel):
    usable_materials: List[str]
    missing_critical_items: List[str]
    group_size_recommendation: int
    number_of_groups: int
    notes: str


class BudgetAnalysis(BaseModel):
    estimated_total_pkr: float = Field(ge=0, allow_inf_nan=False)
    within_budget: bool = Field(strict=True)
    cost_breakdown: List[str]
    cheaper_alternatives: List[str]


class ExperimentPlan(BaseModel):
    title: str
    learning_objectives: List[str]
    required_materials: List[str]
    procedure_steps: List[str]
    scientific_explanation: str
    expected_observations: List[str]
    safety_precautions: List[str]
    alternative_materials: List[str]
    classroom_grouping_and_timing: str
    teacher_approval_note: str = (
        "MANDATORY: This AI-generated plan requires teacher review, approval, "
        "and active classroom supervision before execution."
    )


class ScientificValidationResult(BaseModel):
    is_scientifically_valid: bool = Field(strict=True)
    verified_concepts: List[str]
    issues_found: List[str]
    references_used: List[str]


class SafetyValidationResult(BaseModel):
    status: Literal["PASS", "REVISE", "REJECT"]
    hazards_identified: List[str]
    rejection_or_revision_reason: str
    required_precautions: List[str]


class QuizQuestion(BaseModel):
    question: str
    options: List[str]
    correct_answer: str
    explanation: str


class AssessmentPack(BaseModel):
    worksheet_title: str
    student_instructions: str
    observation_table_prompts: List[str]
    short_answer_questions: List[str]
    quiz: List[QuizQuestion]


# ---------- SHARED LANGGRAPH STATE ----------
class AgentState(BaseModel):
    request: TeacherRequest
    knowledge_base_context: str = ""
    resource_analysis: Optional[ResourceAnalysis] = None
    experiment_plan: Optional[ExperimentPlan] = None
    budget_analysis: Optional[BudgetAnalysis] = None
    scientific_validation: Optional[ScientificValidationResult] = None
    safety_validation: Optional[SafetyValidationResult] = None
    assessment_pack: Optional[AssessmentPack] = None
    revision_count: int = 0
    max_revisions: int = 3
    constraints_passed: bool = False
    feedback_for_replan: str = ""
    final_status: Literal["PENDING", "APPROVED_FOR_TEACHER", "REJECTED"] = "PENDING"