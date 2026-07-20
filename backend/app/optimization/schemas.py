from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OptimizationInsight(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: Literal[
        "metric_issue", "validation_issue", "model_issue",
        "stability_issue", "resource_issue",
    ]
    severity: Literal["info", "warning", "important"]
    title: str
    description: str
    evidence: list[str] = Field(default_factory=list)
    recommendation: str
    source: Literal["Experiment History Rule", "Evaluation Rule"]

