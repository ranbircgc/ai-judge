from datetime import datetime, UTC
from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

class Evaluation(Base):
    __tablename__ = "evaluations"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    methodology_version: Mapped[int] = mapped_column(Integer, default=4, server_default="1")
    question: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), default="auto")
    mode: Mapped[str] = mapped_column(String(20), default="offline")
    generator_models: Mapped[list] = mapped_column(JSON, default=list)
    judge_model: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    stage: Mapped[str] = mapped_column(String(60), default="Queued")
    confidence: Mapped[str | None] = mapped_column(String(30), nullable=True)
    best_model: Mapped[str | None] = mapped_column(String(180), nullable=True)
    final_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    audit: Mapped["EvaluationAudit | None"] = relationship(back_populates="evaluation", cascade="all, delete-orphan", uselist=False)
    responses: Mapped[list["ModelResponse"]] = relationship(back_populates="evaluation", cascade="all, delete-orphan")

class ModelResponse(Base):
    __tablename__ = "model_responses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evaluation_id: Mapped[str] = mapped_column(ForeignKey("evaluations.id"), index=True)
    model_name: Mapped[str] = mapped_column(String(180))
    answer_id: Mapped[str | None] = mapped_column(String(8), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    strengths: Mapped[list | None] = mapped_column(JSON, nullable=True)
    weaknesses: Mapped[list | None] = mapped_column(JSON, nullable=True)
    evaluation: Mapped[Evaluation] = relationship(back_populates="responses")


class AppPreferences(Base):
    __tablename__ = "app_preferences"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    temperature: Mapped[float] = mapped_column(Float, default=0.2)
    max_tokens: Mapped[int] = mapped_column(Integer, default=1200)


class EvaluationAudit(Base):
    """Separate additive table: no modification or loss of legacy case data."""
    __tablename__ = "evaluation_audits"
    evaluation_id: Mapped[str] = mapped_column(ForeignKey("evaluations.id"), primary_key=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    events: Mapped[list] = mapped_column(JSON, default=list)
    telemetry: Mapped[dict] = mapped_column(JSON, default=dict)
    comparisons: Mapped[list] = mapped_column(JSON, default=list)
    objective: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    review: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evaluation: Mapped[Evaluation] = relationship(back_populates="audit")
