from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from math import exp, log

import numpy as np
import pandas as pd

from synthetic_sf.constants import FORECAST_BY_STAGE, NEXT_STEPS, OCR_ROLES, OPPORTUNITY_STAGES, SERVICE_LINES, STAGE_PROBABILITIES


NON_TERMINAL_STAGES = OPPORTUNITY_STAGES[:-2]


@dataclass
class OpportunityArtifacts:
    opportunities: pd.DataFrame
    history: pd.DataFrame
    contact_roles: pd.DataFrame
    lead_opportunity_map: dict[str, str]


def _lead_source_velocity(ctx, source: str) -> float:
    params = ctx.priors.params("velocity_by_lead_source")
    variance = params["variance"]
    if source in {"Partner Referral", "Employee Referral"}:
        base = params["gamma_referral_mu"]
    elif source in {"Web", "Phone Inquiry", "Trade Show"}:
        base = params["gamma_inbound_mu"]
    else:
        base = params["gamma_outbound_mu"]
    return max(0.45, float(ctx.rng.normal(base, variance)))


def _compute_win_probability(ctx, amount: float, committee_size: int, reached_proposal: bool, health_score: float, opp_type: str, complexity: float) -> float:
    win_params = ctx.priors.params("win_probability_by_acv")
    stage_mod = ctx.priors.params("post_proposal_win_rate_modifier")["M_stage"]
    multi_params = ctx.priors.params("win_rate_multithreading_modifier")
    linear = win_params["beta0"] + win_params["beta1"] * log(max(amount, 1.0))
    probability = 1 / (1 + exp(-linear))
    if reached_proposal:
        probability *= stage_mod
    probability *= multi_params["M_e_high"] if committee_size >= multi_params["threshold_high"] else multi_params["M_e_low"]
    probability *= 0.82 + (health_score / 100.0) * 0.38
    probability *= 0.86 + complexity * 0.24
    if opp_type == "Renewal":
        probability *= 1.16
    elif opp_type == "Add-On Business":
        probability *= 1.06
    return max(0.03, min(0.93, probability))


def _sales_cycle_days(ctx, source: str, size_segment: str, complexity: float, opp_type: str) -> int:
    params = ctx.priors.params("sales_cycle_duration")
    base_days = float(ctx.rng.lognormal(mean=params["mu_base"], sigma=params["sigma"]))
    adjusted = base_days * _lead_source_velocity(ctx, source)
    size_factor = {
        "Commercial": 0.82,
        "Mid-Market": 0.96,
        "Upper Mid-Market": 1.14,
        "Enterprise": 1.36,
    }[size_segment]
    type_factor = {"New Business": 1.12, "Existing Business": 0.95, "Add-On Business": 0.88, "Renewal": 0.78}[opp_type]
    adjusted *= size_factor * type_factor * (0.85 + complexity * 0.45)
    return int(max(22, min(620, round(adjusted))))


def _stage_subset(ctx, size_segment: str, complexity: float, opp_type: str) -> list[str]:
    stages = NON_TERMINAL_STAGES.copy()
    if size_segment == "Commercial" and complexity < 0.45 and opp_type in {"Existing Business", "Add-On Business"}:
        stages = [stage for stage in stages if stage not in {"Perception Analysis", "Id. Decision Makers"}]
    elif size_segment == "Mid-Market" and complexity < 0.42 and ctx.rng.random() < 0.35:
        stages = [stage for stage in stages if stage != "Perception Analysis"]
    if opp_type == "Renewal" and "Prospecting" in stages:
        stages = [stage for stage in stages if stage != "Prospecting"]
    return stages


def _expanded_stage_durations(ctx, total_days: int, stage_count: int, complexity: float) -> list[int]:
    params = ctx.priors.params("stage_duration_proportions")
    alpha_scale = 0.82 + complexity * 0.7
    alpha = np.array(
        [
            params["alpha_1"] * alpha_scale,
            params["alpha_2"] * alpha_scale,
            params["alpha_3"] * alpha_scale,
            params["alpha_4"] * alpha_scale,
        ],
        dtype=float,
    )
    bucket_shares = ctx.rng.dirichlet(alpha)
    bucket_days = [max(4, int(total_days * share)) for share in bucket_shares]
    buckets = [
        ["Prospecting", "Qualification"],
        ["Needs Analysis", "Value Proposition", "Id. Decision Makers"],
        ["Perception Analysis", "Proposal/Price Quote"],
        ["Negotiation/Review"],
    ]
    stage_days: list[int] = []
    for bucket, budget in zip(buckets, bucket_days, strict=True):
        if not bucket:
            continue
        split = max(2, budget // len(bucket))
        stage_days.extend([split] * len(bucket))
    return stage_days[:stage_count]


def _current_stage_from_age(age_days: int, stages: list[str], stage_days: list[int]) -> tuple[str, list[str]]:
    cumulative = 0
    path = []
    for stage, days in zip(stages, stage_days, strict=True):
        cumulative += days
        path.append(stage)
        if age_days <= cumulative:
            return stage, path
    return stages[-1], path


def _build_history(opportunity_id: str, amount: float, created_at, close_date, stages: list[str], stage_days: list[int], final_stage: str | None) -> list[dict]:
    history = []
    cursor = pd.Timestamp(created_at).to_pydatetime()
    for stage, days in zip(stages, stage_days, strict=True):
        history.append(
            {
                "OpportunityId": opportunity_id,
                "StageName": stage,
                "Probability": STAGE_PROBABILITIES[stage],
                "Amount": amount,
                "CloseDate": close_date,
                "CreatedDate": cursor,
            }
        )
        cursor = cursor + timedelta(days=int(days))
    if final_stage in {"Closed Won", "Closed Lost"}:
        history.append(
            {
                "OpportunityId": opportunity_id,
                "StageName": final_stage,
                "Probability": STAGE_PROBABILITIES[final_stage],
                "Amount": amount,
                "CloseDate": close_date,
                "CreatedDate": cursor,
            }
        )
    return history


def _opportunity_counts_by_account(ctx, accounts: pd.DataFrame, account_profile: pd.DataFrame) -> dict[str, int]:
    profile = account_profile.set_index("AccountId")
    desired = {}
    raw_total = 0
    for account in accounts.to_dict("records"):
        traits = profile.loc[account["Id"]]
        employee_scale = np.log10(max(int(account["NumberOfEmployees"]), 50))
        complexity = float(traits["ComplexityScore"])
        managed = float(traits["ManagedServicesLikelihood"])
        mean = 0.8 + employee_scale * 1.05 + complexity * 4.5 + managed * 2.2
        if account["Type"] == "Prospect":
            mean *= 0.84
        if account["Type"].startswith("Customer"):
            mean *= 1.16
        gamma_lambda = float(ctx.rng.gamma(shape=2.1 + complexity, scale=max(mean, 0.5) / (2.1 + complexity)))
        count = int(np.clip(ctx.rng.poisson(gamma_lambda), 1, 26 if traits["SizeSegment"] == "Enterprise" else 16))
        desired[account["Id"]] = count
        raw_total += count

    scale = ctx.opportunity_target / max(raw_total, 1)
    for account_id in desired:
        desired[account_id] = int(np.clip(round(desired[account_id] * scale), 1, 32))
    return desired


def generate_opportunities(
    ctx,
    accounts: pd.DataFrame,
    account_profile: pd.DataFrame,
    contacts: pd.DataFrame,
    leads: pd.DataFrame,
    campaigns: pd.DataFrame,
    users: pd.DataFrame,
    lead_to_account: dict[str, str],
    lead_to_contact: dict[str, str],
    account_contacts: dict[str, list[str]],
) -> OpportunityArtifacts:
    ae_ids = users[users["UserRole"].isin(["AE", "Manager"])]["Id"].tolist()
    accounts_by_id = accounts.set_index("Id")
    profile_by_account = account_profile.set_index("AccountId")
    campaign_types = campaigns.set_index("Id")["Type"].to_dict() if not campaigns.empty else {}
    committee_params = ctx.priors.params("buying_committee_size")
    converted_leads = leads[leads["IsConverted"] == True].copy()
    converted_by_account = converted_leads.groupby(converted_leads["Id"].map(lead_to_account)).apply(lambda df: df.to_dict("records")).to_dict()
    desired_counts = _opportunity_counts_by_account(ctx, accounts, account_profile)

    records = []
    history_records = []
    role_records = []
    lead_opportunity_map: dict[str, str] = {}
    target_before_renewals = int(round(ctx.opportunity_target * 0.88))

    def create_opportunity(account_id: str, opp_type: str, created_at, lead_source: str, seed_contact_id: str | None, campaign_id: str | None, lead_id: str | None) -> None:
        nonlocal records, history_records, role_records
        account = accounts_by_id.loc[account_id]
        traits = profile_by_account.loc[account_id]
        created_at = min(pd.Timestamp(created_at), pd.Timestamp(ctx.as_of_date)).to_pydatetime()
        complexity = float(traits["ComplexityScore"])
        size_segment = str(traits["SizeSegment"])
        managed = float(traits["ManagedServicesLikelihood"])
        service_line = str(ctx.rng.choice(SERVICE_LINES))
        base_amount = {
            "Commercial": 55_000,
            "Mid-Market": 140_000,
            "Upper Mid-Market": 320_000,
            "Enterprise": 850_000,
        }[size_segment]
        type_multiplier = {"New Business": 1.0, "Existing Business": 0.82, "Add-On Business": 0.64, "Renewal": 0.58}[opp_type]
        amount = round(float(np.clip(ctx.rng.lognormal(np.log(base_amount * type_multiplier), 0.68), 18_000, 8_500_000)), 2)
        stage_subset = _stage_subset(ctx, size_segment, complexity, opp_type)
        cycle_days = _sales_cycle_days(ctx, lead_source, size_segment, complexity, opp_type)
        stage_days = _expanded_stage_durations(ctx, cycle_days, len(stage_subset), complexity)
        age_days = max(0, (ctx.as_of_date - pd.Timestamp(created_at).date()).days)
        effective_acv_k = np.log1p(amount / 1000.0) * 3.2
        committee_lambda = committee_params["base_lambda"] + committee_params["acv_scalar"] * effective_acv_k + complexity * 1.1
        committee_size = max(2, min(14, int(ctx.rng.poisson(committee_lambda))))
        reached_proposal = "Proposal/Price Quote" in stage_subset and bool(ctx.rng.random() < 0.72)
        win_probability = _compute_win_probability(ctx, amount, committee_size, reached_proposal, float(account["HealthScore"]), opp_type, complexity)
        close_bias = float(ctx.rng.uniform(0.78, 1.14))
        closes_by_now = age_days >= cycle_days * close_bias
        current_stage, traversed = _current_stage_from_age(age_days, stage_subset, stage_days)
        if closes_by_now:
            is_won = bool(ctx.rng.random() < win_probability)
            final_stage = "Closed Won" if is_won else "Closed Lost"
            current_stage = final_stage
            close_date = pd.Timestamp(created_at).date() + timedelta(days=cycle_days)
            is_closed = True
        else:
            is_won = False
            final_stage = None
            close_date = min(ctx.as_of_date + timedelta(days=int(ctx.rng.integers(15, 210))), pd.Timestamp(created_at).date() + timedelta(days=720))
            is_closed = False
        opportunity_id = ctx.id_factory.generate("006")
        history = _build_history(opportunity_id, amount, created_at, close_date, traversed, stage_days[: len(traversed)], final_stage)
        probability = STAGE_PROBABILITIES[current_stage] if not is_closed else (100 if is_won else 0)

        contact_pool = list(account_contacts.get(account_id, []))
        if seed_contact_id and seed_contact_id not in contact_pool:
            contact_pool.insert(0, seed_contact_id)
        if not contact_pool and not contacts.empty:
            contact_pool = [str(contacts.iloc[0]["Id"])]
        desired_committee = min(max(1, committee_size), len(contact_pool))
        selected_contacts = []
        if contact_pool:
            first_contact = seed_contact_id if seed_contact_id in contact_pool else contact_pool[0]
            selected_contacts.append(first_contact)
            while len(selected_contacts) < desired_committee:
                candidate = str(contact_pool[int(ctx.rng.integers(0, len(contact_pool)))])
                if candidate not in selected_contacts:
                    selected_contacts.append(candidate)
        primary_index = int(ctx.rng.integers(0, len(selected_contacts))) if selected_contacts else 0
        for idx, contact_id in enumerate(selected_contacts):
            role_records.append(
                {
                    "OpportunityId": opportunity_id,
                    "ContactId": contact_id,
                    "Role": str(
                        ctx.rng.choice(
                            OCR_ROLES,
                            p=[0.12, 0.13, 0.10, 0.08, 0.12, 0.11, 0.13, 0.17, 0.04],
                        )
                    ),
                    "IsPrimary": idx == primary_index,
                }
            )

        records.append(
            {
                "Id": opportunity_id,
                "AccountId": account_id,
                "OwnerId": str(ctx.rng.choice(ae_ids)),
                "Name": f"{account['Name']} - {service_line}",
                "StageName": current_stage,
                "Probability": probability,
                "ForecastCategoryName": FORECAST_BY_STAGE[current_stage],
                "Type": opp_type,
                "LeadSource": lead_source,
                "CampaignId": campaign_id,
                "Amount": amount,
                "CloseDate": close_date,
                "NextStep": NEXT_STEPS[current_stage] if ctx.rng.random() > 0.06 else None,
                "Description": f"{service_line} engagement for {account['Industry']} modernization with complexity score {complexity:.2f}.",
                "IsClosed": is_closed,
                "IsWon": is_won,
                "CreatedDate": pd.Timestamp(created_at).to_pydatetime(),
            }
        )
        history_records.extend(history)
        if lead_id:
            lead_opportunity_map[lead_id] = opportunity_id

    candidate_accounts = accounts.sample(n=len(accounts), random_state=ctx.seed)["Id"].tolist()
    for account_id in candidate_accounts:
        seed_leads = converted_by_account.get(account_id, [])
        account = accounts_by_id.loc[account_id]
        created_floor = max(pd.Timestamp(account["CreatedDate"]), pd.Timestamp(ctx.start_date))
        desired = max(desired_counts.get(account_id, 1), len(seed_leads))
        renewal_share = 0.18 if str(account["Type"]).startswith("Customer") else 0.02
        for idx in range(desired):
            if len(records) >= target_before_renewals:
                break
            lead_row = seed_leads[idx] if idx < len(seed_leads) else None
            if lead_row is not None:
                opp_type = "New Business" if account["Type"] == "Prospect" else str(ctx.rng.choice(["New Business", "Existing Business"], p=[0.64, 0.36]))
                created_at = lead_row["ConvertedDate"] or lead_row["CreatedDate"]
                lead_source = lead_row["LeadSource"]
                campaign_id = lead_row["_CampaignId"]
                seed_contact_id = lead_to_contact.get(lead_row["Id"])
                lead_id = lead_row["Id"]
            else:
                type_probs = (
                    [0.42, 0.14, 0.12, 0.02]
                    if account["Type"] == "Prospect"
                    else [0.16, 0.32, 0.30, renewal_share]
                )
                type_probs = np.array(type_probs, dtype=float)
                type_probs = type_probs / type_probs.sum()
                opp_type = str(
                    ctx.rng.choice(
                        ["New Business", "Existing Business", "Add-On Business", "Renewal"],
                        p=type_probs,
                    )
                )
                created_at = created_floor + pd.to_timedelta(int(ctx.rng.integers(10, 700)), unit="D")
                created_at = min(created_at, pd.Timestamp(ctx.as_of_date))
                lead_source = str(ctx.rng.choice(["Web", "Partner Referral", "Trade Show", "Internal", "Other"], p=[0.28, 0.18, 0.15, 0.24, 0.15]))
                campaign_id = None
                seed_contact_id = account_contacts.get(account_id, [None])[0]
                lead_id = None
            create_opportunity(
                account_id=account_id,
                opp_type=opp_type,
                created_at=created_at,
                lead_source=lead_source,
                seed_contact_id=seed_contact_id,
                campaign_id=campaign_id,
                lead_id=lead_id,
            )
        if len(records) >= target_before_renewals:
            break

    return OpportunityArtifacts(
        opportunities=pd.DataFrame(records).sort_values("CreatedDate").reset_index(drop=True),
        history=pd.DataFrame(history_records).sort_values(["OpportunityId", "CreatedDate"]).reset_index(drop=True),
        contact_roles=pd.DataFrame(role_records).drop_duplicates(["OpportunityId", "ContactId"]).reset_index(drop=True),
        lead_opportunity_map=lead_opportunity_map,
    )


def append_renewal_opportunities(
    ctx,
    opportunities: pd.DataFrame,
    opportunity_history: pd.DataFrame,
    opportunity_contact_roles: pd.DataFrame,
    accounts: pd.DataFrame,
    account_profile: pd.DataFrame,
    contracts: pd.DataFrame,
    account_contacts: dict[str, list[str]],
    users: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if contracts.empty:
        return opportunities, opportunity_history, opportunity_contact_roles

    target_total = ctx.opportunity_target
    if len(opportunities) >= target_total:
        return opportunities, opportunity_history, opportunity_contact_roles

    ae_ids = users[users["UserRole"].isin(["AE", "Manager", "CSM"])]["Id"].tolist()
    accounts_by_id = accounts.set_index("Id")
    profile_by_account = account_profile.set_index("AccountId")
    additions = []
    history_additions = []
    role_additions = []
    renewable = contracts.sort_values("EndDate").head(target_total - len(opportunities))

    for contract in renewable.to_dict("records"):
        account = accounts_by_id.loc[contract["AccountId"]]
        profile = profile_by_account.loc[contract["AccountId"]]
        complexity = float(profile["ComplexityScore"])
        created_at = max(pd.Timestamp(contract["EndDate"]) - pd.to_timedelta(int(ctx.rng.integers(90, 180)), unit="D"), pd.Timestamp(ctx.start_date))
        amount = round(float(np.clip(ctx.rng.lognormal(np.log(95_000 * (1 + complexity)), 0.52), 22_000, 1_800_000)), 2)
        opp_id = ctx.id_factory.generate("006")
        win_probability = min(0.94, 0.42 + (float(account["HealthScore"]) / 100.0) * 0.46)
        is_won = bool(ctx.rng.random() < win_probability and pd.Timestamp(contract["EndDate"]).date() <= ctx.as_of_date)
        current_stage = "Closed Won" if is_won else "Negotiation/Review"
        close_date = min(pd.Timestamp(contract["EndDate"]).date(), ctx.as_of_date) if is_won else pd.Timestamp(contract["EndDate"]).date()
        additions.append(
            {
                "Id": opp_id,
                "AccountId": contract["AccountId"],
                "OwnerId": str(ctx.rng.choice(ae_ids)),
                "Name": f"{account['Name']} - Renewal Services",
                "StageName": current_stage,
                "Probability": STAGE_PROBABILITIES[current_stage],
                "ForecastCategoryName": FORECAST_BY_STAGE[current_stage],
                "Type": "Renewal",
                "LeadSource": "Internal",
                "CampaignId": None,
                "Amount": amount,
                "CloseDate": close_date,
                "NextStep": NEXT_STEPS[current_stage],
                "Description": "Renewal motion driven by contract expiration and service continuity planning.",
                "IsClosed": current_stage == "Closed Won",
                "IsWon": current_stage == "Closed Won",
                "CreatedDate": created_at.to_pydatetime(),
            }
        )
        stage_path = ["Qualification", "Needs Analysis", "Proposal/Price Quote", "Negotiation/Review"]
        cursor = created_at.to_pydatetime()
        for stage in stage_path:
            history_additions.append(
                {
                    "OpportunityId": opp_id,
                    "StageName": stage,
                    "Probability": STAGE_PROBABILITIES[stage],
                    "Amount": amount,
                    "CloseDate": close_date,
                    "CreatedDate": cursor,
                }
            )
            cursor = cursor + timedelta(days=int(ctx.rng.integers(10, 28)))
        if current_stage == "Closed Won":
            history_additions.append(
                {
                    "OpportunityId": opp_id,
                    "StageName": "Closed Won",
                    "Probability": 100,
                    "Amount": amount,
                    "CloseDate": close_date,
                    "CreatedDate": cursor,
                }
            )
        contacts = account_contacts.get(contract["AccountId"], [])[: int(max(2, min(6, 2 + round(complexity * 4))))]
        for idx, contact_id in enumerate(contacts):
            role_additions.append(
                {
                    "OpportunityId": opp_id,
                    "ContactId": contact_id,
                    "Role": str(ctx.rng.choice(["Decision Maker", "Economic Buyer", "Technical Buyer", "Executive Sponsor", "Influencer"])),
                    "IsPrimary": idx == 0,
                }
            )
        if len(opportunities) + len(additions) >= target_total:
            break

    opportunities = pd.concat([opportunities, pd.DataFrame(additions)], ignore_index=True).sort_values("CreatedDate").reset_index(drop=True)
    opportunity_history = pd.concat([opportunity_history, pd.DataFrame(history_additions)], ignore_index=True).sort_values(["OpportunityId", "CreatedDate"])
    opportunity_contact_roles = pd.concat([opportunity_contact_roles, pd.DataFrame(role_additions)], ignore_index=True).drop_duplicates(["OpportunityId", "ContactId"])
    return opportunities, opportunity_history, opportunity_contact_roles.reset_index(drop=True)
