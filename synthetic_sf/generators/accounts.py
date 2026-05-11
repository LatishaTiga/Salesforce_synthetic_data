from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from synthetic_sf.constants import ACCOUNT_TYPES, ENGAGEMENT_TIERS, INDUSTRIES, RATINGS, REGION_COUNTRIES, REGION_WEIGHTS, SALUTATIONS, VERTICALS
from synthetic_sf.utils.dates import seasonally_weighted_date


INDUSTRY_VERTICAL_MAP = {
    "Technology": "Cloud Transformation",
    "Telecommunications": "Cloud Transformation",
    "Banking": "Data Platform",
    "Finance": "Data Platform",
    "Healthcare": "AI & Automation",
    "Manufacturing": "ERP Modernization",
    "Government": "Cybersecurity",
    "Insurance": "Managed Services",
}

DEPARTMENT_TITLES = {
    "Technology": ["CTO", "VP Engineering", "Enterprise Architect", "Director of Applications", "Head of Platforms"],
    "IT": ["CIO", "Director of Infrastructure", "IT Program Manager", "Cloud Transformation Lead"],
    "Operations": ["COO", "Transformation Director", "PMO Lead", "VP Operations"],
    "Finance": ["CFO", "Finance Director", "Controller", "FP&A Director"],
    "Procurement": ["Procurement Manager", "Strategic Sourcing Lead", "Vendor Management Lead"],
    "Security": ["CISO", "Security Architect", "GRC Lead", "Security Program Director"],
    "Data": ["Chief Data Officer", "Director of Data Engineering", "Analytics Lead"],
}


def _choose_geo(ctx) -> tuple[str, str, str]:
    region = str(ctx.rng.choice(list(REGION_WEIGHTS.keys()), p=list(REGION_WEIGHTS.values())))
    country, states = REGION_COUNTRIES[region][int(ctx.rng.integers(0, len(REGION_COUNTRIES[region])))]
    state = states[int(ctx.rng.integers(0, len(states)))]
    return region, country, state


def _account_size_segment(employee_count: int) -> str:
    if employee_count >= 8_000:
        return "Enterprise"
    if employee_count >= 1_500:
        return "Upper Mid-Market"
    if employee_count >= 300:
        return "Mid-Market"
    return "Commercial"


def generate_accounts(ctx, users: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str], pd.DataFrame]:
    ae_ids = users[users["UserRole"].isin(["AE", "Manager", "CSM"])]["Id"].tolist()
    records = []
    profiles = []
    region_map: dict[str, str] = {}

    for _ in range(ctx.account_rows):
        account_id = ctx.id_factory.generate("001")
        region, country, state = _choose_geo(ctx)
        revenue = round(float(ctx.rng.lognormal(mean=18.05, sigma=1.1)), 2)
        employees = int(max(40, min(120_000, revenue / float(ctx.rng.uniform(3_600, 11_500)))))
        size_segment = _account_size_segment(employees)
        account_type = ctx.rng.choice(
            ACCOUNT_TYPES,
            p=[0.38, 0.31, 0.09, 0.08, 0.03, 0.11],
        )
        industry = str(ctx.rng.choice(INDUSTRIES))
        vertical = INDUSTRY_VERTICAL_MAP.get(industry, str(ctx.rng.choice(VERTICALS)))
        engagement = str(ctx.rng.choice(ENGAGEMENT_TIERS, p=[0.16, 0.28, 0.34, 0.22]))
        managed_services_likelihood = float(
            np.clip(
                0.18
                + (0.30 if vertical == "Managed Services" else 0.0)
                + (0.12 if engagement in {"Strategic", "Growth"} else 0.0)
                + (0.08 if account_type.startswith("Customer") else 0.0)
                + float(ctx.rng.normal(0.0, 0.08)),
                0.04,
                0.95,
            )
        )
        complexity_score = float(
            np.clip(
                0.25
                + np.log10(max(employees, 50)) / 5.2
                + (0.12 if vertical in {"AI & Automation", "Cybersecurity", "ERP Modernization"} else 0.0)
                + float(ctx.rng.normal(0.0, 0.07)),
                0.15,
                1.0,
            )
        )
        deployment_count = int(max(0, ctx.rng.poisson(0.7 + managed_services_likelihood * 1.8)))
        created = seasonally_weighted_date(ctx.rng, ctx.start_date, ctx.as_of_date)
        health = round(float(np.clip(66 + (managed_services_likelihood * 10) + ctx.rng.normal(0, 11), 28, 94)), 2)
        account_name = ctx.faker.company()
        region_map[account_id] = region
        records.append(
            {
                "Id": account_id,
                "Name": account_name,
                "Type": account_type,
                "Industry": industry,
                "AnnualRevenue": revenue,
                "NumberOfEmployees": employees,
                "BillingCountry": country,
                "BillingState": state,
                "Website": f"www.{account_name.lower().replace(' ', '').replace(',', '').replace('&', 'and')}.com"[:255],
                "Rating": str(ctx.rng.choice(RATINGS, p=[0.20, 0.44, 0.36])),
                "OwnerId": str(ctx.rng.choice(ae_ids)),
                "CreatedDate": created,
                "Vertical": vertical,
                "EngagementTier": engagement,
                "ExpansionLikelihood": round(float(np.clip((health / 100.0) + managed_services_likelihood * 0.15, 0.05, 0.95)), 3),
                "HealthScore": health,
            }
        )
        profiles.append(
            {
                "AccountId": account_id,
                "Region": region,
                "SizeSegment": size_segment,
                "ComplexityScore": round(complexity_score, 4),
                "ManagedServicesLikelihood": round(managed_services_likelihood, 4),
                "DeploymentCount": deployment_count,
                "BaseHealth": health,
            }
        )

    accounts = pd.DataFrame(records).sort_values("CreatedDate").reset_index(drop=True)
    account_profile = pd.DataFrame(profiles)
    return accounts, region_map, account_profile


def generate_contacts(
    ctx,
    accounts: pd.DataFrame,
    account_profile: pd.DataFrame,
    leads: pd.DataFrame,
    lead_to_account: dict[str, str],
) -> tuple[pd.DataFrame, dict[str, str], dict[str, list[str]]]:
    contact_records = []
    lead_to_contact: dict[str, str] = {}
    account_contacts: defaultdict[str, list[str]] = defaultdict(list)
    accounts_by_id = accounts.set_index("Id")
    profile_by_account = account_profile.set_index("AccountId")

    converted = leads[leads["IsConverted"] == True].copy()
    converted.sort_values("CreatedDate", inplace=True)
    for row in converted.to_dict("records"):
        account_id = lead_to_account[row["Id"]]
        contact_id = ctx.id_factory.generate("003")
        lead_to_contact[row["Id"]] = contact_id
        account_contacts[account_id].append(contact_id)
        contact_records.append(
            {
                "Id": contact_id,
                "AccountId": account_id,
                "Salutation": row["Salutation"],
                "FirstName": row["FirstName"],
                "LastName": row["LastName"],
                "Email": row["Email"],
                "Phone": row["Phone"],
                "Department": "Technology",
                "Title": "Director of Technology",
                "LeadSource": row["LeadSource"],
                "ReportsToId": None,
                "LastActivityDate": row["ConvertedDate"].date() if row["ConvertedDate"] else row["CreatedDate"].date(),
                "CreatedDate": row["CreatedDate"],
            }
        )

    desired_contacts = {}
    for account in accounts.to_dict("records"):
        profile = profile_by_account.loc[account["Id"]]
        complexity = float(profile["ComplexityScore"])
        managed = float(profile["ManagedServicesLikelihood"])
        employee_scale = np.log10(max(int(account["NumberOfEmployees"]), 50))
        mean_contacts = np.exp(0.85 + employee_scale * 0.62 + complexity * 1.2 + managed * 0.7)
        if account["Type"] == "Prospect":
            mean_contacts *= 0.72
        desired = int(np.clip(ctx.rng.lognormal(np.log(mean_contacts), 0.55), 2, 46))
        desired_contacts[account["Id"]] = desired

    current_total = sum(desired_contacts.values())
    target_total = ctx.contact_target
    if current_total > 0:
        scale = target_total / current_total
        for account_id in desired_contacts:
            desired_contacts[account_id] = int(np.clip(round(desired_contacts[account_id] * scale), 2, 60))

    for account in accounts.to_dict("records"):
        account_id = account["Id"]
        desired = max(desired_contacts[account_id], len(account_contacts[account_id]))
        while len(account_contacts[account_id]) < desired:
            contact_id = ctx.id_factory.generate("003")
            first_name = ctx.faker.first_name()
            last_name = ctx.faker.last_name()
            dept = str(ctx.rng.choice(list(DEPARTMENT_TITLES.keys()), p=[0.24, 0.14, 0.16, 0.12, 0.10, 0.12, 0.12]))
            created = pd.Timestamp(account["CreatedDate"]) + pd.to_timedelta(int(ctx.rng.integers(0, 540)), unit="D")
            created = min(created, pd.Timestamp(ctx.as_of_date))
            last_activity = min(
                ctx.as_of_date,
                (created + pd.to_timedelta(int(ctx.rng.integers(8, 560)), unit="D")).date(),
            )
            manager = None
            if account_contacts[account_id] and ctx.rng.random() < 0.48:
                manager = str(account_contacts[account_id][int(ctx.rng.integers(0, len(account_contacts[account_id])) )])
            email_domain = accounts_by_id.at[account_id, "Website"].replace("www.", "") if pd.notna(accounts_by_id.at[account_id, "Website"]) else ctx.faker.domain_name()
            contact_records.append(
                {
                    "Id": contact_id,
                    "AccountId": account_id,
                    "Salutation": str(ctx.rng.choice(SALUTATIONS)),
                    "FirstName": first_name,
                    "LastName": last_name,
                    "Email": f"{first_name.lower()}.{last_name.lower()}@{email_domain}",
                    "Phone": ctx.faker.phone_number(),
                    "Department": dept,
                    "Title": str(ctx.rng.choice(DEPARTMENT_TITLES[dept])),
                    "LeadSource": str(ctx.rng.choice(["Web", "Trade Show", "Partner Referral", "Internal", "Other"])),
                    "ReportsToId": manager,
                    "LastActivityDate": last_activity,
                    "CreatedDate": created.to_pydatetime(),
                }
            )
            account_contacts[account_id].append(contact_id)

    contacts = pd.DataFrame(contact_records).sort_values("CreatedDate").reset_index(drop=True)
    return contacts, lead_to_contact, dict(account_contacts)
