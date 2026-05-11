from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

from synthetic_sf.constants import LEAD_SOURCES, RATINGS, SALUTATIONS
from synthetic_sf.utils.dates import seasonally_weighted_date


CAMPAIGN_MEMBER_STATUSES = {
    "Email": ["Sent", "Responded"],
    "Webinar": ["Registered", "Attended"],
    "Conference": ["Visited Booth", "Followed Up"],
    "Partner": ["Introduced", "Accepted"],
    "Direct Mail": ["Sent", "Responded"],
    "Other": ["Touched", "Responded"],
}

CAMPAIGN_TO_LEAD_SOURCE = {
    "Email": "Web",
    "Webinar": "Web",
    "Conference": "Trade Show",
    "Partner": "Partner Referral",
    "Direct Mail": "Other",
    "Other": "Other",
}


def generate_leads(
    ctx,
    campaigns: pd.DataFrame,
    users: pd.DataFrame,
    accounts: pd.DataFrame,
    account_profile: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, str]]:
    sdrs = users[users["UserRole"].isin(["SDR", "Manager"])]["Id"].tolist()
    visitor_prior = ctx.priors.params("visitor_to_lead_rate")
    mql_prior = ctx.priors.params("lead_to_mql_conversion")
    sql_prior = ctx.priors.params("mql_to_sql_conversion")

    accounts_by_id = accounts.set_index("Id")
    profile_by_account = account_profile.set_index("AccountId")
    campaign_lookup = campaigns.set_index("Id").to_dict("index") if not campaigns.empty else {}
    campaign_ids = campaigns["Id"].tolist()
    lead_records = []
    campaign_member_records = []
    lead_to_account: dict[str, str] = {}

    visitor_to_lead_rate = float(ctx.rng.beta(visitor_prior["alpha"], visitor_prior["beta"]))
    base_mql_rate = float(ctx.rng.beta(mql_prior["alpha"], mql_prior["beta"]))
    sql_base = float(ctx.rng.beta(sql_prior["P_base_alpha"], sql_prior["P_base_beta"]))
    source_weights = [0.24, 0.08, 0.16, 0.05, 0.17, 0.09, 0.06, 0.15]

    candidate_accounts = accounts.sample(
        n=min(len(accounts), max(ctx.account_rows, 1)),
        replace=False,
        random_state=ctx.seed,
    )["Id"].tolist()

    for _ in range(ctx.lead_target):
        lead_id = ctx.id_factory.generate("00Q")
        created = seasonally_weighted_date(ctx.rng, ctx.start_date, ctx.as_of_date)
        target_account_id = str(candidate_accounts[int(ctx.rng.integers(0, len(candidate_accounts)))])
        account = accounts_by_id.loc[target_account_id]
        profile = profile_by_account.loc[target_account_id]
        from_campaign = bool(ctx.rng.random() < min(0.88, visitor_to_lead_rate * 16.0))
        member_touch_count = int(np.clip(ctx.rng.poisson(1.8 if from_campaign else 0.45), 0, 4))
        assigned_campaign_ids = []
        if campaign_ids and member_touch_count > 0:
            draw_count = min(member_touch_count, len(campaign_ids))
            assigned_campaign_ids = ctx.rng.choice(campaign_ids, size=draw_count, replace=False).tolist()

        if assigned_campaign_ids:
            primary_campaign_id = str(assigned_campaign_ids[0])
            primary_campaign_type = str(campaign_lookup[primary_campaign_id]["Type"])
            source = CAMPAIGN_TO_LEAD_SOURCE[primary_campaign_type]
        else:
            primary_campaign_id = None
            source = str(ctx.rng.choice(LEAD_SOURCES, p=source_weights))

        response_days = int(ctx.rng.integers(1, 95))
        account_fit = float(
            np.clip(
                0.86
                + float(profile["ComplexityScore"]) * 0.18
                + float(profile["ManagedServicesLikelihood"]) * 0.12
                + (0.08 if account["Industry"] in {"Technology", "Finance", "Healthcare", "Manufacturing"} else -0.04),
                0.65,
                1.28,
            )
        )
        source_factor = {
            "Partner Referral": 1.18,
            "Web": 1.05,
            "Trade Show": 1.02,
            "Phone Inquiry": 0.95,
            "Purchased List": 0.72,
            "Other": 0.90,
            "Internal": 1.08,
            "Employee Referral": 1.12,
        }[source]
        mql_rate = float(np.clip(base_mql_rate * account_fit * source_factor + ctx.rng.normal(0, 0.035), 0.08, 0.92))
        became_mql = bool(ctx.rng.random() < mql_rate)
        sql_probability = sql_base * float(np.exp(-sql_prior["k"] * max(0, response_days - 24))) * account_fit * source_factor
        sql_probability = float(np.clip(sql_probability, 0.02, 0.34))
        converted = became_mql and bool(ctx.rng.random() < sql_probability)
        converted_date = created + timedelta(days=response_days + int(ctx.rng.integers(2, 28))) if converted else None
        if converted_date is not None and converted_date.date() > ctx.as_of_date:
            converted_date = pd.Timestamp(ctx.as_of_date).to_pydatetime()
        lead_to_account[lead_id] = target_account_id if converted else target_account_id

        first_name = ctx.faker.first_name()
        last_name = ctx.faker.last_name()
        company_name = account["Name"] if ctx.rng.random() < 0.76 else ctx.faker.company()
        status = (
            "Closed - Converted"
            if converted
            else "Working - Contacted"
            if became_mql
            else str(ctx.rng.choice(["Open - Not Contacted", "Closed - Not Converted"], p=[0.77, 0.23]))
        )
        rating = "Hot" if converted else "Warm" if became_mql else str(ctx.rng.choice(RATINGS, p=[0.10, 0.35, 0.55]))
        lead_records.append(
            {
                "Id": lead_id,
                "Salutation": str(ctx.rng.choice(SALUTATIONS)),
                "FirstName": first_name,
                "LastName": last_name,
                "Email": f"{first_name.lower()}.{last_name.lower()}@{ctx.faker.domain_name()}",
                "Phone": ctx.faker.phone_number(),
                "Company": company_name,
                "Industry": account["Industry"],
                "LeadSource": source,
                "Status": status,
                "Rating": rating,
                "OwnerId": str(ctx.rng.choice(sdrs)),
                "CreatedDate": created,
                "ConvertedDate": converted_date,
                "IsConverted": converted,
                "ConvertedAccountId": None,
                "ConvertedContactId": None,
                "ConvertedOpportunityId": None,
                "_CampaignId": primary_campaign_id,
            }
        )
        for campaign_id in assigned_campaign_ids:
            campaign_type = str(campaign_lookup[campaign_id]["Type"])
            campaign_member_records.append(
                {
                    "CampaignId": campaign_id,
                    "LeadId": lead_id,
                    "ContactId": None,
                    "Status": str(ctx.rng.choice(CAMPAIGN_MEMBER_STATUSES[campaign_type])),
                }
            )

    leads = pd.DataFrame(lead_records).sort_values("CreatedDate").reset_index(drop=True)
    campaign_members = pd.DataFrame(campaign_member_records)
    return leads, campaign_members, lead_to_account
