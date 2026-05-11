from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from faker import Faker

from synthetic_sf.priors import PriorRepository
from synthetic_sf.utils.ids import SalesforceIdFactory


@dataclass
class GenerationContext:
    rows: int
    seed: int = 42
    as_of_date: date = date(2026, 5, 11)
    config_path: Path = Path("configs/priors.yaml")
    priors: PriorRepository = field(init=False)
    rng: np.random.Generator = field(init=False)
    faker: Faker = field(init=False)
    id_factory: SalesforceIdFactory = field(init=False)
    start_date: date = field(init=False)
    target_counts: dict[str, int] = field(init=False)

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(self.seed)
        self.faker = Faker()
        self.faker.seed_instance(self.seed)
        self.priors = PriorRepository.from_yaml(self.config_path)
        self.id_factory = SalesforceIdFactory(self.rng)
        self.start_date = self.as_of_date - timedelta(days=730)
        self.target_counts = self._build_target_counts()

    def _scaled_int(self, low_multiplier: float, high_multiplier: float, floor: int = 1, ceiling: int | None = None) -> int:
        value = int(round(self.rows * float(self.rng.uniform(low_multiplier, high_multiplier))))
        value = max(floor, value)
        if ceiling is not None:
            value = min(value, ceiling)
        return value

    def _build_target_counts(self) -> dict[str, int]:
        return {
            "Account": self.rows,
            "User": min(70, max(40, int(round(self.rows * 0.11)))),
            "Lead": self._scaled_int(18.0, 27.5, floor=8_000 if self.rows >= 500 else max(self.rows * 6, 100)),
            "Contact": self._scaled_int(6.5, 10.5, floor=3_000 if self.rows >= 500 else max(self.rows * 3, 150)),
            "Opportunity": self._scaled_int(4.2, 8.4, floor=2_000 if self.rows >= 500 else max(self.rows * 2, 100)),
            "Campaign": min(300, max(100, int(round(self.rows * 0.32)))),
            "Case": self._scaled_int(6.0, 12.0, floor=3_000 if self.rows >= 500 else max(self.rows * 2, 100)),
            "CampaignMember": self._scaled_int(30.0, 55.0, floor=15_000 if self.rows >= 500 else max(self.rows * 10, 250)),
        }

    @property
    def account_rows(self) -> int:
        return self.target_counts["Account"]

    @property
    def user_rows(self) -> int:
        return self.target_counts["User"]

    @property
    def campaign_rows(self) -> int:
        return self.target_counts["Campaign"]

    @property
    def contact_target(self) -> int:
        return self.target_counts["Contact"]

    @property
    def lead_target(self) -> int:
        return self.target_counts["Lead"]

    @property
    def opportunity_target(self) -> int:
        return self.target_counts["Opportunity"]

    @property
    def case_target(self) -> int:
        return self.target_counts["Case"]

    @property
    def campaign_member_target(self) -> int:
        return self.target_counts["CampaignMember"]

    @property
    def chunk_size(self) -> int:
        return 5_000 if self.rows >= 500 else 1_000
