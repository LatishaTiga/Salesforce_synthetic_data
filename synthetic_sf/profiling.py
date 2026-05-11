from __future__ import annotations

from typing import Any

import pandas as pd

from synthetic_sf.schemas.models import DatasetBundle


def build_profile(bundle: DatasetBundle) -> dict[str, Any]:
    tables = bundle.tables
    accounts = tables["Account"]
    contacts = tables["Contact"]
    leads = tables["Lead"]
    opportunities = tables["Opportunity"]
    cases = tables["Case"]
    opportunity_history = tables["OpportunityHistory"]
    ocr = tables["OpportunityContactRole"]
    tasks = tables["Task"]
    events = tables["Event"]
    contracts = tables["Contract"]

    closed_opps = opportunities[opportunities["IsClosed"] == True]
    open_pipeline = opportunities[opportunities["IsClosed"] == False]
    won_opps = opportunities[opportunities["IsWon"] == True]
    avg_cycle = (
        (pd.to_datetime(closed_opps["CloseDate"], format="mixed") - pd.to_datetime(closed_opps["CreatedDate"], format="mixed")).dt.days.mean()
        if not closed_opps.empty
        else 0
    )
    stage_velocity = (
        opportunity_history.sort_values(["OpportunityId", "CreatedDate"])
        .groupby("StageName")
        .agg(records=("OpportunityId", "count"))
        .to_dict("index")
    )
    opportunity_per_account = opportunities.groupby("AccountId").size()
    contacts_per_account = contacts.groupby("AccountId").size()
    ocr_per_opp = ocr.groupby("OpportunityId").size()
    activity_per_opp = tasks.groupby("WhatId").size().add(events.groupby("WhatId").size(), fill_value=0)
    cases_per_account = cases.groupby("AccountId").size() if not cases.empty else pd.Series(dtype=float)
    contracts_per_account = contracts.groupby("AccountId").size() if not contracts.empty else pd.Series(dtype=float)
    region_map = {
        "United States": "North America",
        "Canada": "North America",
        "United Kingdom": "EMEA",
        "Germany": "EMEA",
        "France": "EMEA",
        "United Arab Emirates": "EMEA",
        "India": "APAC",
        "Singapore": "APAC",
        "Australia": "APAC",
        "Japan": "APAC",
        "Brazil": "LATAM",
        "Mexico": "LATAM",
        "Chile": "LATAM",
        "Colombia": "LATAM",
    }
    return {
        "object_counts": {name: len(frame) for name, frame in tables.items()},
        "lead_conversion_rate": round(float(leads["IsConverted"].mean()), 4) if not leads.empty else 0.0,
        "opportunity_win_rate": round(float(closed_opps["IsWon"].mean()), 4) if not closed_opps.empty else 0.0,
        "open_pipeline_amount": round(float(open_pipeline["Amount"].sum()), 2) if not open_pipeline.empty else 0.0,
        "closed_won_amount": round(float(won_opps["Amount"].sum()), 2) if not won_opps.empty else 0.0,
        "average_sales_cycle_days": round(float(avg_cycle), 2) if avg_cycle else 0.0,
        "case_sla_breach_rate": round(float(cases["SLA_Breached"].mean()), 4) if not cases.empty else 0.0,
        "active_contracts": int((contracts["Status"] == "Activated").sum()) if not contracts.empty else 0,
        "relationship_cardinality": {
            "contacts_per_account_mean": round(float(contacts_per_account.mean()), 3) if not contacts_per_account.empty else 0.0,
            "contacts_per_account_p90": round(float(contacts_per_account.quantile(0.9)), 3) if not contacts_per_account.empty else 0.0,
            "opportunities_per_account_mean": round(float(opportunity_per_account.mean()), 3) if not opportunity_per_account.empty else 0.0,
            "opportunities_per_account_p90": round(float(opportunity_per_account.quantile(0.9)), 3) if not opportunity_per_account.empty else 0.0,
            "ocr_per_opportunity_mean": round(float(ocr_per_opp.mean()), 3) if not ocr_per_opp.empty else 0.0,
            "activities_per_opportunity_mean": round(float(activity_per_opp.mean()), 3) if not activity_per_opp.empty else 0.0,
            "cases_per_account_mean": round(float(cases_per_account.mean()), 3) if not cases_per_account.empty else 0.0,
            "contracts_per_account_mean": round(float(contracts_per_account.mean()), 3) if not contracts_per_account.empty else 0.0,
        },
        "regional_distribution": accounts["BillingCountry"].map(region_map).value_counts(normalize=True).round(4).to_dict(),
        "acv_distribution": {
            "median": round(float(opportunities["Amount"].median()), 2) if not opportunities.empty else 0.0,
            "p90": round(float(opportunities["Amount"].quantile(0.9)), 2) if not opportunities.empty else 0.0,
            "p99": round(float(opportunities["Amount"].quantile(0.99)), 2) if not opportunities.empty else 0.0,
        },
        "stage_velocity_records": stage_velocity,
    }
