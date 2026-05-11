from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import BaseModel, Field


class Manifest(BaseModel):
    seed: int
    rows: int
    generated_at: str
    as_of_date: str
    config_path: str
    object_counts: dict[str, int]
    dataset_hash: str


class ValidationIssue(BaseModel):
    severity: str
    rule: str
    object_name: str
    message: str
    sample_count: int = 0
    sample_ids: list[str] = Field(default_factory=list)


class ValidationReport(BaseModel):
    valid: bool
    strict_valid: bool
    issue_count: int
    issues: list[ValidationIssue] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


@dataclass
class DatasetBundle:
    tables: dict[str, pd.DataFrame]
    manifest: Manifest | None = None
    output_dir: Path | None = None
