from __future__ import annotations

from datetime import timedelta

import pandas as pd

from synthetic_sf.constants import REGION_WEIGHTS, USER_ROLES


ROLE_TITLES = {
    "AE": ("Sales", "Account Executive"),
    "SDR": ("Sales Development", "Sales Development Representative"),
    "SE": ("Solutions Consulting", "Solutions Engineer"),
    "Manager": ("Sales Leadership", "Regional Sales Manager"),
    "RevOps": ("Revenue Operations", "Revenue Operations Analyst"),
    "CSM": ("Customer Success", "Customer Success Manager"),
}


def generate_users(ctx) -> pd.DataFrame:
    role_weights = [0.30, 0.18, 0.18, 0.12, 0.08, 0.14]
    regions = list(REGION_WEIGHTS.keys())
    region_weights = list(REGION_WEIGHTS.values())
    records = []

    for _ in range(ctx.user_rows):
        role = ctx.rng.choice(USER_ROLES, p=role_weights)
        department, title = ROLE_TITLES[role]
        hire_date = ctx.start_date - timedelta(days=int(ctx.rng.integers(90, 1600)))
        records.append(
            {
                "Id": ctx.id_factory.generate("005"),
                "Name": ctx.faker.name(),
                "Title": title,
                "UserRole": role,
                "Department": department,
                "Region": ctx.rng.choice(regions, p=region_weights),
                "IsActive": bool(ctx.rng.random() > 0.06),
                "HireDate": hire_date,
            }
        )

    return pd.DataFrame(records)
