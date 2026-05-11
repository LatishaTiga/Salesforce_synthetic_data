from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

from synthetic_sf.constants import EVENT_SHOW_AS, EVENT_TYPES, TASK_PRIORITIES, TASK_STATUSES, TASK_SUBJECTS


def generate_activities(
    ctx,
    opportunities: pd.DataFrame,
    opportunity_contact_roles: pd.DataFrame,
    accounts: pd.DataFrame,
    account_profile: pd.DataFrame,
    users: pd.DataFrame,
    account_regions: dict[str, str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    touch_params = ctx.priors.params("touchpoints_per_deal")
    regional_params = ctx.priors.params("digital_interaction_regional_scalar")
    users_by_region = users.groupby("Region")["Id"].apply(list).to_dict()
    opp_primary_contacts = (
        opportunity_contact_roles[opportunity_contact_roles["IsPrimary"]]
        .groupby("OpportunityId")["ContactId"]
        .first()
        .to_dict()
    )
    opp_committee_size = opportunity_contact_roles.groupby("OpportunityId").size().to_dict()
    accounts_by_id = accounts.set_index("Id")
    profile_by_account = account_profile.set_index("AccountId")

    task_records = []
    event_records = []

    for opp in opportunities.to_dict("records"):
        region = account_regions.get(opp["AccountId"], "North America")
        account_profile_row = profile_by_account.loc[opp["AccountId"]]
        regional_scalar = 1.0
        if region == "EMEA":
            regional_scalar = regional_params["S_EU"]
        elif region == "APAC":
            regional_scalar = regional_params["S_APAC"]
        complexity = float(account_profile_row["ComplexityScore"])
        committee_size = int(opp_committee_size.get(opp["Id"], 1))
        cycle_days = max(14, int((pd.Timestamp(opp["CloseDate"]) - pd.Timestamp(opp["CreatedDate"])).days))
        lifecycle_scalar = 0.92 + min(cycle_days, 360) / 210.0
        effective_acv_k = np.log1p(opp["Amount"] / 1000.0)
        mean_touchpoints = (
            touch_params["beta0"]
            + touch_params["beta1"] * effective_acv_k * 2.1
            + committee_size * 0.34
        ) * regional_scalar * (0.78 + lifecycle_scalar * 0.38) * (0.78 + complexity * 0.32)
        probability = touch_params["theta"] / (touch_params["theta"] + max(mean_touchpoints, 1))
        count = int(np.clip(ctx.rng.negative_binomial(touch_params["theta"], probability), 4, 38))
        anchor_start = pd.Timestamp(opp["CreatedDate"])
        anchor_end = pd.Timestamp(min(opp["CloseDate"], ctx.as_of_date))
        if anchor_end <= anchor_start:
            anchor_end = anchor_start + pd.to_timedelta(14, unit="D")
        who_id = opp_primary_contacts.get(opp["Id"])
        owner_pool = users_by_region.get(region) or [opp["OwnerId"]]

        for _ in range(count):
            activity_day = anchor_start + pd.to_timedelta(int(ctx.rng.integers(0, max(1, (anchor_end - anchor_start).days + 1))), unit="D")
            owner_id = str(ctx.rng.choice(owner_pool))
            if ctx.rng.random() < 0.66:
                task_records.append(
                    {
                        "Id": ctx.id_factory.generate("00T"),
                        "OwnerId": owner_id,
                        "Subject": str(ctx.rng.choice(TASK_SUBJECTS, p=[0.30, 0.22, 0.03, 0.29, 0.16])),
                        "Status": "Completed" if activity_day.date() <= ctx.as_of_date else str(ctx.rng.choice(TASK_STATUSES)),
                        "Priority": str(ctx.rng.choice(TASK_PRIORITIES, p=[0.28, 0.54, 0.18])),
                        "WhatId": opp["Id"],
                        "WhoId": who_id,
                        "ActivityDate": activity_day.date(),
                        "CreatedDate": activity_day.to_pydatetime(),
                    }
                )
            else:
                start_dt = activity_day.to_pydatetime() + timedelta(hours=int(ctx.rng.integers(8, 18)))
                event_records.append(
                    {
                        "Id": ctx.id_factory.generate("00U"),
                        "Subject": f"{accounts_by_id.at[opp['AccountId'], 'Name']} {opp['StageName']} sync",
                        "Type": str(ctx.rng.choice(EVENT_TYPES, p=[0.18, 0.11, 0.51, 0.03, 0.09, 0.08])),
                        "ShowAs": str(ctx.rng.choice(EVENT_SHOW_AS, p=[0.72, 0.10, 0.03, 0.15])),
                        "WhatId": opp["Id"],
                        "WhoId": who_id,
                        "StartDateTime": start_dt,
                        "EndDateTime": start_dt + timedelta(minutes=int(ctx.rng.integers(30, 95))),
                    }
                )

    tasks = pd.DataFrame(task_records).sort_values("CreatedDate").reset_index(drop=True)
    events = pd.DataFrame(event_records).sort_values("StartDateTime").reset_index(drop=True)
    return tasks, events
