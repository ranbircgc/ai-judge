from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

class EvaluationCreate(BaseModel):
    question: str = Field(min_length=3, max_length=20000)
    generator_models: list[str] = Field(min_length=1, max_length=8)
    judge_model: str = Field(min_length=1)
    category: str = "auto"
    mode: str = "offline"
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=1200, ge=64, le=8192)
    profile: Literal["fast","balanced","deep"] = "balanced"
    reviewer_model: str | None = Field(default=None, max_length=180)
    reference: str = Field(default="", max_length=12000)
    seed: int = Field(default=42, ge=0, le=2147483647)
    context_tokens: Literal[4096,8192,16384] = 8192
    benchmark_id: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def validate_options(self):
        if self.profile == "deep" and not 2 <= len(self.generator_models) <= 4:
            raise ValueError("Deep mode requires two to four generators (two judgments per pair)")
        if self.reviewer_model == self.judge_model:
            raise ValueError("Select a different model for independent review")
        if self.profile == "fast" and self.reviewer_model:
            raise ValueError("Fast mode does not include a reviewer")
        if self.max_tokens >= self.context_tokens - 512:
            raise ValueError("Output limit must leave room for the prompt in context")
        return self

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str):
        value = value.strip()
        if len(value) < 3: raise ValueError("Enter at least three characters")
        return value

    @field_validator("generator_models")
    @classmethod
    def unique_generators(cls, values: list[str]):
        if len(values) != len(set(values)): raise ValueError("Duplicate generator models are not allowed")
        return values

    @field_validator("mode")
    @classmethod
    def valid_mode(cls, value: str):
        if value != "offline": raise ValueError("Only offline evaluation is implemented; web verification is not available")
        return value

class ResponseOut(BaseModel):
    model_name: str; answer_id: str | None; content: str | None; status: str
    duration_ms: int | None; token_count: int | None; error: str | None
    scores: dict | None; strengths: list[str] | None; weaknesses: list[str] | None
    model_config = {"from_attributes": True}

class AuditOut(BaseModel):
    config: dict = Field(default_factory=dict)
    events: list = Field(default_factory=list)
    telemetry: dict = Field(default_factory=dict)
    comparisons: list = Field(default_factory=list)
    objective: dict | None = None
    review: dict | None = None
    model_config = {"from_attributes": True}

class EvaluationOut(BaseModel):
    id: str; methodology_version: int = 1; question: str; category: str; mode: str; generator_models: list[str]; judge_model: str
    status: str; stage: str; confidence: str | None; best_model: str | None
    final_answer: str | None; rationale: str | None; error: str | None; created_at: datetime; completed_at: datetime | None
    responses: list[ResponseOut] = Field(default_factory=list)
    audit: AuditOut | None = None
    model_config = {"from_attributes": True}

class SettingsIn(BaseModel):
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=1200, ge=64, le=8192)
    model_config = {"extra": "forbid"}
