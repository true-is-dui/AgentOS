from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]


class Status(StrEnum):
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"


class Provider(StrEnum):
    DEEPSEEK = "deepseek"
    OPENAI = "openai"


class ModelChoice(BaseModel, frozen=True):
    provider: Provider
    model: str = Field(min_length=1, max_length=128, pattern=r"^\S+$")


class CreateTask(BaseModel):
    selection: ModelChoice | None = None
    goal: Text


class RenameTask(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class StartTurn(BaseModel):
    after_turn: int = Field(ge=1)
    text: Text


class SteerRequest(BaseModel):
    text: Text


class AnswerRequest(BaseModel):
    interrupt_id: str
    answer: Text


class Question(BaseModel):
    question: Text
    options: list[Text] = Field(min_length=2, max_length=3)
    recommended: Text

    @model_validator(mode="after")
    def validate_recommendation(self):
        if self.recommended not in self.options or len(set(self.options)) != len(self.options):
            raise ValueError("推荐项必须属于候选项，候选项不能重复")
        return self


class Conflict(Exception):
    """The requested action conflicts with the task or filesystem state."""
