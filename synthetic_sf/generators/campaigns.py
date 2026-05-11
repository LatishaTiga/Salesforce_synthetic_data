from __future__ import annotations

from datetime import timedelta

import pandas as pd

from synthetic_sf.constants import CAMPAIGN_TYPES, SERVICE_LINES
from synthetic_sf.utils.dates import seasonally_weighted_date


def generate_campaigns(ctx) -> pd.DataFrame:
    records = []
    fiscal_tokens = ["FY24", "FY25", "FY26"]

    for _ in range(ctx.campaign_rows):
        campaign_type = ctx.rng.choice(CAMPAIGN_TYPES, p=[0.28, 0.24, 0.16, 0.12, 0.10, 0.10])
        start = seasonally_weighted_date(ctx.rng, ctx.start_date, ctx.as_of_date).date()
        duration = int(ctx.rng.integers(14, 90))
        end = min(start + timedelta(days=duration), ctx.as_of_date)
        if end < ctx.as_of_date - timedelta(days=30):
            status = "Completed"
        elif start > ctx.as_of_date:
            status = "Planned"
        else:
            status = ctx.rng.choice(["In Progress", "Aborted"], p=[0.88, 0.12])
        service_line = ctx.rng.choice(SERVICE_LINES)
        budget = round(float(ctx.rng.lognormal(mean=10.2, sigma=0.45)), 2)
        actual = round(budget * float(ctx.rng.uniform(0.72, 1.18)), 2)
        expected_revenue = round(budget * float(ctx.rng.uniform(4.0, 14.0)), 2)
        quarter = f"Q{((start.month - 1) // 3) + 1}"
        records.append(
            {
                "Id": ctx.id_factory.generate("701"),
                "Name": f"{quarter} {ctx.rng.choice(fiscal_tokens)} {service_line} {campaign_type}",
                "Type": campaign_type,
                "Status": status,
                "StartDate": start,
                "EndDate": end,
                "BudgetedCost": budget,
                "ActualCost": actual,
                "ExpectedRevenue": expected_revenue,
            }
        )

    return pd.DataFrame(records).sort_values("StartDate").reset_index(drop=True)
