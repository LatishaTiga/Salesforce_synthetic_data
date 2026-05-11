from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class PriorDefinition(BaseModel):
    variable_name: str
    distribution: str
    applies_to: list[str]
    formula: str
    parameter_defaults: dict[str, float] = Field(default_factory=dict)
    confidence: str
    tunable_ranges: dict[str, dict[str, float]] = Field(default_factory=dict)


class PriorRepository(BaseModel):
    priors: dict[str, PriorDefinition]
    source_path: Path

    @classmethod
    def from_yaml(cls, path: str | Path) -> "PriorRepository":
        source = Path(path)
        payload = yaml.safe_load(source.read_text())
        entries = payload.get("synthetic_crm_priors", [])
        priors = {entry["variable_name"]: PriorDefinition.model_validate(entry) for entry in entries}
        return cls(priors=priors, source_path=source)

    def get(self, name: str) -> PriorDefinition:
        return self.priors[name]

    def params(self, name: str) -> dict[str, float]:
        return dict(self.get(name).parameter_defaults)

    def tunable_ranges(self, name: str) -> dict[str, dict[str, float]]:
        return dict(self.get(name).tunable_ranges)

    def summary(self) -> list[dict[str, Any]]:
        return [
            {
                "variable_name": prior.variable_name,
                "distribution": prior.distribution,
                "applies_to": prior.applies_to,
                "parameter_defaults": prior.parameter_defaults,
            }
            for prior in self.priors.values()
        ]
