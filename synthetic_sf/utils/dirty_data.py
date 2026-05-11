from __future__ import annotations

from datetime import timedelta

import pandas as pd


def inject_dirty_data(dataset: dict[str, pd.DataFrame], rng) -> dict[str, pd.DataFrame]:
    accounts = dataset["Account"].copy()
    contacts = dataset["Contact"].copy()
    leads = dataset["Lead"].copy()
    opportunities = dataset["Opportunity"].copy()
    tasks = dataset["Task"].copy()
    campaign_members = dataset["CampaignMember"].copy()
    opportunity_contact_roles = dataset["OpportunityContactRole"].copy()
    as_of_ts = pd.Timestamp(dataset.get("_as_of_date"))

    if len(accounts) >= 10:
        dup_count = max(1, len(accounts) // 50)
        duplicates = accounts.sample(n=dup_count, random_state=int(rng.integers(0, 1_000_000))).copy()
        duplicates["Id"] = [dataset["_id_factory"]("Account") for _ in range(len(duplicates))]
        duplicates["Name"] = duplicates["Name"].str.replace("Inc", "INC", regex=False).str.replace(",", "", regex=False)
        duplicates["Website"] = duplicates["Website"].fillna("").str.replace("www.", "", regex=False)
        accounts = pd.concat([accounts, duplicates], ignore_index=True)

    for frame, column in [(contacts, "Phone"), (leads, "Phone")]:
        if len(frame) > 0:
            idx = frame.sample(n=max(1, len(frame) // 30), random_state=int(rng.integers(0, 1_000_000))).index
            frame.loc[idx, column] = ["CALL-ME", "12345", "+1 (800) ???"][: len(idx)] if len(idx) <= 3 else "12345"

    if len(accounts) > 0:
        idx = accounts.sample(n=max(1, len(accounts) // 40), random_state=int(rng.integers(0, 1_000_000))).index
        accounts.loc[idx, "Name"] = accounts.loc[idx, "Name"].str.upper()

    if len(opportunities) > 0:
        stale_candidates = opportunities[
            (~opportunities["IsClosed"]) & (pd.to_datetime(opportunities["CreatedDate"]) < (as_of_ts - pd.Timedelta(days=180)))
        ]
        if not stale_candidates.empty:
            stale_idx = stale_candidates.sample(
                n=min(max(1, len(opportunities) // 25), len(stale_candidates)),
                random_state=int(rng.integers(0, 1_000_000)),
            ).index
            opportunities.loc[stale_idx, "NextStep"] = None
            opportunities.loc[stale_idx, "CloseDate"] = pd.to_datetime(opportunities.loc[stale_idx, "CloseDate"]) + pd.Timedelta(days=45)
            opportunities.loc[stale_idx, "Probability"] = opportunities.loc[stale_idx, "Probability"].clip(lower=5)

    if len(tasks) > 0:
        orphan_idx = tasks.sample(n=max(1, len(tasks) // 100), random_state=int(rng.integers(0, 1_000_000))).index
        tasks.loc[orphan_idx, "WhoId"] = "003ORPHANCONTACT0X"

    if len(campaign_members) > 0:
        orphan_idx = campaign_members.sample(
            n=max(1, len(campaign_members) // 120),
            random_state=int(rng.integers(0, 1_000_000)),
        ).index
        campaign_members.loc[orphan_idx, "LeadId"] = campaign_members.loc[orphan_idx, "LeadId"].fillna("00QORPHANLEAD0000")

    if len(opportunity_contact_roles) > 0:
        orphan_idx = opportunity_contact_roles.sample(
            n=max(1, len(opportunity_contact_roles) // 150),
            random_state=int(rng.integers(0, 1_000_000)),
        ).index
        opportunity_contact_roles.loc[orphan_idx, "ContactId"] = "003ORPHANCONTACT0X"

    if len(contacts) > 0:
        stale_contacts = contacts.sample(n=max(1, len(contacts) // 20), random_state=int(rng.integers(0, 1_000_000))).index
        contacts.loc[stale_contacts, "LastActivityDate"] = (
            pd.to_datetime(contacts.loc[stale_contacts, "CreatedDate"]) - pd.to_timedelta(rng.integers(30, 200, len(stale_contacts)), unit="D")
        ).dt.date

    if len(tasks) > 0:
        delayed_idx = tasks.sample(n=max(1, len(tasks) // 18), random_state=int(rng.integers(0, 1_000_000))).index
        tasks.loc[delayed_idx, "CreatedDate"] = pd.to_datetime(tasks.loc[delayed_idx, "ActivityDate"]) + pd.to_timedelta(
            rng.integers(1, 8, len(delayed_idx)), unit="D"
        )

    dataset["Account"] = accounts
    dataset["Contact"] = contacts
    dataset["Lead"] = leads
    dataset["Opportunity"] = opportunities
    dataset["Task"] = tasks
    dataset["CampaignMember"] = campaign_members
    dataset["OpportunityContactRole"] = opportunity_contact_roles
    dataset.pop("_id_factory", None)
    dataset.pop("_as_of_date", None)
    return dataset
