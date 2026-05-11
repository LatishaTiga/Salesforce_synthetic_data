from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

from synthetic_sf.constants import CASE_ORIGINS, CASE_PRIORITIES, CASE_REASONS, CASE_STATUSES, CASE_TYPES


def generate_cases(
    ctx,
    accounts: pd.DataFrame,
    account_profile: pd.DataFrame,
    contracts: pd.DataFrame,
    opportunities: pd.DataFrame,
    account_regions: dict[str, str],
) -> pd.DataFrame:
    if contracts.empty:
        return pd.DataFrame(columns=["Id", "AccountId", "Status", "Priority", "Origin", "Type", "CaseReason", "OpenedDate", "ClosedDate", "SLA_Breached"])

    churn_params = ctx.priors.params("regional_churn_risk_modifier")
    accounts_by_id = accounts.set_index("Id")
    profile_by_account = account_profile.set_index("AccountId")
    contract_summary = (
        contracts.groupby("AccountId")
        .agg(contract_count=("Id", "count"), active_contracts=("Status", lambda s: (s == "Activated").sum()))
        .reset_index()
    )
    contract_map = contract_summary.set_index("AccountId").to_dict("index")
    won_amount_map = opportunities[opportunities["IsWon"] == True].groupby("AccountId")["Amount"].sum().to_dict()
    deployment_dates = contracts.groupby("AccountId")["StartDate"].apply(list).to_dict()

    case_targets = {}
    raw_total = 0
    for account_id, summary in contract_map.items():
        account = accounts_by_id.loc[account_id]
        profile = profile_by_account.loc[account_id]
        region = account_regions.get(account_id, "North America")
        region_scalar = churn_params["S_churn"] if region == "North America" else 1.0
        employee_scale = np.log10(max(int(account["NumberOfEmployees"]), 50))
        contract_value_scale = np.log10(max(float(won_amount_map.get(account_id, 50_000.0)), 10_000.0))
        managed = float(profile["ManagedServicesLikelihood"])
        deployment_count = int(profile["DeploymentCount"])
        mean = (
            1.2
            + employee_scale * 1.45
            + contract_value_scale * 0.95
            + managed * 6.4
            + deployment_count * 0.9
            + summary["active_contracts"] * 0.75
        ) * region_scalar
        lam = float(ctx.rng.gamma(shape=2.3 + managed * 1.2, scale=max(mean, 0.5) / (2.3 + managed * 1.2)))
        count = int(np.clip(ctx.rng.poisson(lam), 2, 60))
        case_targets[account_id] = count
        raw_total += count

    scale = ctx.case_target / max(raw_total, 1)
    for account_id in case_targets:
        case_targets[account_id] = int(np.clip(round(case_targets[account_id] * scale), 2, 80))

    records = []
    for account_id, target_count in sorted(case_targets.items(), key=lambda item: item[1], reverse=True):
        account = accounts_by_id.loc[account_id]
        profile = profile_by_account.loc[account_id]
        deployment_windows = deployment_dates.get(account_id, [])
        for _ in range(target_count):
            use_deployment_spike = bool(deployment_windows and ctx.rng.random() < min(0.62, 0.28 + float(profile["ManagedServicesLikelihood"]) * 0.4))
            if use_deployment_spike:
                deployment_date = pd.Timestamp(deployment_windows[int(ctx.rng.integers(0, len(deployment_windows)))])
                opened = deployment_date + pd.to_timedelta(int(ctx.rng.integers(7, 95)), unit="D")
            else:
                opened = pd.Timestamp(account["CreatedDate"]) + pd.to_timedelta(int(ctx.rng.integers(20, 710)), unit="D")
            opened = min(opened, pd.Timestamp(ctx.as_of_date))
            priority = str(ctx.rng.choice(CASE_PRIORITIES, p=[0.24, 0.52, 0.24]))
            issue_type = str(ctx.rng.choice(CASE_TYPES, p=[0.28, 0.57, 0.15]))
            status = str(ctx.rng.choice(CASE_STATUSES, p=[0.07, 0.23, 0.10, 0.60]))
            close_delta = int(ctx.rng.integers(2, 38 if priority != "High" else 19))
            closed_date = None if status != "Closed" else (opened + timedelta(days=close_delta)).to_pydatetime()
            sla_breached = bool(priority == "High" and close_delta > 9) or bool(priority == "Medium" and close_delta > 18)
            records.append(
                {
                    "Id": ctx.id_factory.generate("500"),
                    "AccountId": account_id,
                    "Status": status,
                    "Priority": priority,
                    "Origin": str(ctx.rng.choice(CASE_ORIGINS)),
                    "Type": issue_type,
                    "CaseReason": str(ctx.rng.choice(CASE_REASONS)),
                    "OpenedDate": opened.to_pydatetime(),
                    "ClosedDate": closed_date,
                    "SLA_Breached": sla_breached,
                }
            )

    return pd.DataFrame(records).sort_values("OpenedDate").reset_index(drop=True)


def update_account_health(accounts: pd.DataFrame, cases: pd.DataFrame, contracts: pd.DataFrame, opportunities: pd.DataFrame) -> pd.DataFrame:
    accounts = accounts.copy()
    won_accounts = set(opportunities[opportunities["IsWon"]]["AccountId"])
    contract_accounts = set(contracts["AccountId"]) if not contracts.empty else set()
    case_agg = (
        cases.groupby("AccountId")
        .agg(case_count=("Id", "count"), breached=("SLA_Breached", "sum"), open_cases=("Status", lambda s: (s != "Closed").sum()))
        .reset_index()
        if not cases.empty
        else pd.DataFrame(columns=["AccountId", "case_count", "breached", "open_cases"])
    )
    metrics = case_agg.set_index("AccountId").to_dict("index")

    updated_rows = []
    for account in accounts.to_dict("records"):
        metric = metrics.get(account["Id"], {"case_count": 0, "breached": 0, "open_cases": 0})
        base_health = 79 if account["Id"] in contract_accounts else 63
        health = base_health - metric["case_count"] * 0.85 - metric["breached"] * 3.1 - metric["open_cases"] * 1.8
        if account["Id"] in won_accounts:
            health += 6.5
        health = max(18.0, min(98.0, float(health)))
        account["HealthScore"] = round(health, 2)
        account["ExpansionLikelihood"] = round(max(0.05, min(0.95, health / 100.0 + 0.12)), 3)
        if account["Id"] in contract_accounts:
            account["Type"] = "Customer - Direct"
            account["Rating"] = "Hot" if health >= 76 else "Warm"
        updated_rows.append(account)

    return pd.DataFrame(updated_rows)
