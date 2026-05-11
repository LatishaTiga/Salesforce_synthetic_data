from __future__ import annotations

from datetime import datetime

import pandas as pd

from synthetic_sf.constants import OPPORTUNITY_STAGES, PICKLIST_FIELDS, REGION_COUNTRIES
from synthetic_sf.context import GenerationContext
from synthetic_sf.generators.dataset import SalesforceDatasetGenerator
from synthetic_sf.schemas.models import DatasetBundle, ValidationIssue, ValidationReport


def validate_bundle(bundle: DatasetBundle, strict: bool = False, verify_reproducibility: bool = False) -> ValidationReport:
    issues: list[ValidationIssue] = []
    metrics: dict[str, float | int | str] = {}
    tables = bundle.tables

    issues.extend(_validate_picklists(tables))
    issues.extend(_validate_foreign_keys(tables))
    issues.extend(_validate_dates(tables))
    issues.extend(_validate_probabilities(tables["Opportunity"]))
    issues.extend(_validate_stage_coherence(tables["Opportunity"]))
    issues.extend(_validate_stage_history(tables["OpportunityHistory"]))
    issues.extend(_validate_statistical_distributions(tables))

    if verify_reproducibility and bundle.manifest is not None:
        issues.extend(_validate_reproducibility(bundle))

    metrics["error_count"] = sum(1 for issue in issues if issue.severity == "error")
    metrics["warning_count"] = sum(1 for issue in issues if issue.severity == "warning")
    metrics["distribution_summary"] = _distribution_summary(tables)
    valid = metrics["error_count"] == 0
    strict_valid = valid and metrics["warning_count"] == 0
    return ValidationReport(valid=valid, strict_valid=strict_valid, issue_count=len(issues), issues=issues, metrics=metrics)


def _to_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, format="mixed", errors="coerce")


def _validate_picklists(tables: dict[str, pd.DataFrame]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for object_name, field_map in PICKLIST_FIELDS.items():
        frame = tables.get(object_name)
        if frame is None or frame.empty:
            continue
        for field, allowed in field_map.items():
            invalid = frame[~frame[field].isin(allowed) & frame[field].notna()]
            if not invalid.empty:
                sample_ids = invalid["Id"].head(5).tolist() if "Id" in invalid.columns else invalid.index.astype(str).tolist()[:5]
                issues.append(
                    ValidationIssue(
                        severity="error",
                        rule="valid_picklists",
                        object_name=object_name,
                        message=f"{field} contains values outside the Salesforce picklist.",
                        sample_count=len(invalid),
                        sample_ids=sample_ids,
                    )
                )
    return issues


def _validate_foreign_keys(tables: dict[str, pd.DataFrame]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    account_ids = set(tables["Account"]["Id"])
    contact_ids = set(tables["Contact"]["Id"])
    lead_ids = set(tables["Lead"]["Id"])
    user_ids = set(tables["User"]["Id"])
    opp_ids = set(tables["Opportunity"]["Id"])
    campaign_ids = set(tables["Campaign"]["Id"])

    relationships = [
        ("Account", "OwnerId", user_ids, "User", "error"),
        ("Lead", "OwnerId", user_ids, "User", "error"),
        ("Contact", "AccountId", account_ids, "Account", "error"),
        ("Contact", "ReportsToId", contact_ids, "Contact", "warning"),
        ("Opportunity", "AccountId", account_ids, "Account", "error"),
        ("Opportunity", "OwnerId", user_ids, "User", "error"),
        ("Opportunity", "CampaignId", campaign_ids, "Campaign", "warning"),
        ("Task", "WhatId", opp_ids, "Opportunity", "warning"),
        ("Task", "WhoId", contact_ids | lead_ids, "Lead/Contact", "warning"),
        ("Event", "WhatId", opp_ids, "Opportunity", "warning"),
        ("Event", "WhoId", contact_ids | lead_ids, "Lead/Contact", "warning"),
        ("Case", "AccountId", account_ids, "Account", "error"),
        ("Contract", "AccountId", account_ids, "Account", "error"),
        ("OpportunityContactRole", "OpportunityId", opp_ids, "Opportunity", "error"),
        ("OpportunityContactRole", "ContactId", contact_ids, "Contact", "warning"),
        ("CampaignMember", "CampaignId", campaign_ids, "Campaign", "error"),
        ("CampaignMember", "LeadId", lead_ids, "Lead", "warning"),
        ("CampaignMember", "ContactId", contact_ids, "Contact", "warning"),
    ]

    for object_name, field, valid_ids, target, severity in relationships:
        frame = tables[object_name]
        if frame.empty or field not in frame.columns:
            continue
        invalid = frame[frame[field].notna() & ~frame[field].isin(valid_ids)]
        if not invalid.empty:
            sample_ids = invalid["Id"].head(5).tolist() if "Id" in invalid.columns else invalid.index.astype(str).tolist()[:5]
            issues.append(
                ValidationIssue(
                    severity=severity,
                    rule="fk_integrity",
                    object_name=object_name,
                    message=f"{field} contains references missing from {target}.",
                    sample_count=len(invalid),
                    sample_ids=sample_ids,
                )
            )
    return issues


def _validate_dates(tables: dict[str, pd.DataFrame]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    leads = tables["Lead"]
    invalid = leads[leads["ConvertedDate"].notna() & (_to_datetime(leads["ConvertedDate"]) < _to_datetime(leads["CreatedDate"]))]
    if not invalid.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="date_consistency",
                object_name="Lead",
                message="ConvertedDate cannot be earlier than CreatedDate.",
                sample_count=len(invalid),
                sample_ids=invalid["Id"].head(5).tolist(),
            )
        )

    opportunities = tables["Opportunity"]
    invalid = opportunities[_to_datetime(opportunities["CloseDate"]) < _to_datetime(opportunities["CreatedDate"])]
    if not invalid.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="date_consistency",
                object_name="Opportunity",
                message="CloseDate cannot be earlier than CreatedDate.",
                sample_count=len(invalid),
                sample_ids=invalid["Id"].head(5).tolist(),
            )
        )

    events = tables["Event"]
    invalid = events[_to_datetime(events["EndDateTime"]) < _to_datetime(events["StartDateTime"])]
    if not invalid.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="date_consistency",
                object_name="Event",
                message="EndDateTime cannot be earlier than StartDateTime.",
                sample_count=len(invalid),
                sample_ids=invalid["Id"].head(5).tolist(),
            )
        )

    tasks = tables["Task"]
    delayed = tasks[_to_datetime(tasks["CreatedDate"]) > (_to_datetime(tasks["ActivityDate"]) + pd.to_timedelta(30, unit="D"))]
    if not delayed.empty:
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="date_consistency",
                object_name="Task",
                message="Tasks include heavily delayed logging after the activity date.",
                sample_count=len(delayed),
                sample_ids=delayed["Id"].head(5).tolist(),
            )
        )

    cases = tables["Case"]
    invalid = cases[cases["ClosedDate"].notna() & (_to_datetime(cases["ClosedDate"]) < _to_datetime(cases["OpenedDate"]))]
    if not invalid.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="date_consistency",
                object_name="Case",
                message="ClosedDate cannot be earlier than OpenedDate.",
                sample_count=len(invalid),
                sample_ids=invalid["Id"].head(5).tolist(),
            )
        )

    contracts = tables["Contract"]
    invalid = contracts[_to_datetime(contracts["EndDate"]) < _to_datetime(contracts["StartDate"])]
    if not invalid.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="date_consistency",
                object_name="Contract",
                message="EndDate cannot be earlier than StartDate.",
                sample_count=len(invalid),
                sample_ids=invalid["Id"].head(5).tolist(),
            )
        )
    return issues


def _validate_probabilities(opportunities: pd.DataFrame) -> list[ValidationIssue]:
    invalid = opportunities[(opportunities["Probability"] < 0) | (opportunities["Probability"] > 100)]
    if invalid.empty:
        return []
    return [
        ValidationIssue(
            severity="error",
            rule="probability_ranges",
            object_name="Opportunity",
            message="Probability must stay within the 0-100 Salesforce range.",
            sample_count=len(invalid),
            sample_ids=invalid["Id"].head(5).tolist(),
        )
    ]


def _validate_stage_coherence(opportunities: pd.DataFrame) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    invalid_closed = opportunities[
        ((opportunities["StageName"] == "Closed Won") & (~opportunities["IsClosed"] | ~opportunities["IsWon"]))
        | ((opportunities["StageName"] == "Closed Lost") & (~opportunities["IsClosed"] | opportunities["IsWon"]))
        | ((~opportunities["StageName"].isin(["Closed Won", "Closed Lost"])) & opportunities["IsClosed"])
    ]
    if not invalid_closed.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="stage_close_coherence",
                object_name="Opportunity",
                message="Opportunity terminal stage and close flags are inconsistent.",
                sample_count=len(invalid_closed),
                sample_ids=invalid_closed["Id"].head(5).tolist(),
            )
        )
    return issues


def _validate_stage_history(history: pd.DataFrame) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    order = {stage: idx for idx, stage in enumerate(OPPORTUNITY_STAGES)}
    bad_ids = []
    for opportunity_id, group in history.sort_values("CreatedDate").groupby("OpportunityId"):
        stages = group["StageName"].tolist()
        indexes = [order[stage] for stage in stages if stage in order]
        if indexes != sorted(indexes):
            bad_ids.append(opportunity_id)
    if bad_ids:
        issues.append(
            ValidationIssue(
                severity="error",
                rule="no_impossible_transitions",
                object_name="OpportunityHistory",
                message="Opportunity history includes out-of-order stage transitions.",
                sample_count=len(bad_ids),
                sample_ids=bad_ids[:5],
            )
        )
    return issues


def _country_region_map() -> dict[str, str]:
    mapping = {}
    for region, countries in REGION_COUNTRIES.items():
        for country, _ in countries:
            mapping[country] = region
    return mapping


def _distribution_summary(tables: dict[str, pd.DataFrame]) -> dict[str, float | dict]:
    opportunities = tables["Opportunity"]
    leads = tables["Lead"]
    tasks = tables["Task"]
    events = tables["Event"]
    accounts = tables["Account"]
    history = tables["OpportunityHistory"]

    closed = opportunities[opportunities["IsClosed"] == True]
    opp_per_account = opportunities.groupby("AccountId").size()
    contacts_per_account = tables["Contact"].groupby("AccountId").size()
    ocr_per_opp = tables["OpportunityContactRole"].groupby("OpportunityId").size()
    activity_per_opp = (
        tasks.groupby("WhatId").size().add(events.groupby("WhatId").size(), fill_value=0)
        if (not tasks.empty or not events.empty)
        else pd.Series(dtype=float)
    )
    stage_counts = opportunities["StageName"].value_counts(normalize=True).round(4).to_dict()
    cycle_days = (
        (pd.to_datetime(closed["CloseDate"], format="mixed") - pd.to_datetime(closed["CreatedDate"], format="mixed")).dt.days
        if not closed.empty
        else pd.Series(dtype=float)
    )
    history_sorted = history.sort_values(["OpportunityId", "CreatedDate"]).copy()
    if not history_sorted.empty:
        history_sorted["_ts"] = pd.to_datetime(history_sorted["CreatedDate"], format="mixed")
        history_sorted["StageGapDays"] = history_sorted.groupby("OpportunityId")["_ts"].diff().dt.days
        flattened = history_sorted["StageGapDays"].dropna()
    else:
        flattened = pd.Series(dtype=float)
    return {
        "lead_conversion_rate": round(float(leads["IsConverted"].mean()), 4) if not leads.empty else 0.0,
        "closed_win_rate": round(float(closed["IsWon"].mean()), 4) if not closed.empty else 0.0,
        "median_acv": round(float(opportunities["Amount"].median()), 2) if not opportunities.empty else 0.0,
        "p90_acv": round(float(opportunities["Amount"].quantile(0.9)), 2) if not opportunities.empty else 0.0,
        "avg_opportunities_per_account": round(float(opp_per_account.mean()), 3) if not opp_per_account.empty else 0.0,
        "avg_contacts_per_account": round(float(contacts_per_account.mean()), 3) if not contacts_per_account.empty else 0.0,
        "avg_buying_committee_size": round(float(ocr_per_opp.mean()), 3) if not ocr_per_opp.empty else 0.0,
        "avg_activities_per_opportunity": round(float(activity_per_opp.mean()), 3) if not activity_per_opp.empty else 0.0,
        "avg_sales_cycle_days": round(float(cycle_days.mean()), 3) if not cycle_days.empty else 0.0,
        "avg_stage_transition_days": round(float(flattened.mean()), 3) if not flattened.empty else 0.0,
        "regional_distribution": accounts["BillingCountry"].map(_country_region_map()).value_counts(normalize=True).round(4).to_dict(),
        "stage_distribution": stage_counts,
    }


def _validate_statistical_distributions(tables: dict[str, pd.DataFrame]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    summary = _distribution_summary(tables)
    opportunities = tables["Opportunity"]
    leads = tables["Lead"]

    if not (0.01 <= summary["lead_conversion_rate"] <= 0.20):
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="conversion_funnel_consistency",
                object_name="Lead",
                message="Lead conversion rate falls outside the expected medium-scale services range.",
            )
        )

    if not (0.12 <= summary["closed_win_rate"] <= 0.55):
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="win_rate_calibration",
                object_name="Opportunity",
                message="Closed win rate falls outside the expected consultative services range.",
            )
        )

    if not (15_000 <= summary["median_acv"] <= 1_500_000) or not (summary["p90_acv"] > summary["median_acv"]):
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="acv_distribution_sanity",
                object_name="Opportunity",
                message="Opportunity ACV distribution looks implausible for the configured services model.",
            )
        )

    if not (2.0 <= summary["avg_buying_committee_size"] <= 7.5):
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="stakeholder_distribution",
                object_name="OpportunityContactRole",
                message="Average buying committee size is outside the expected medium-scale band.",
            )
        )

    if not (8.0 <= summary["avg_activities_per_opportunity"] <= 35.0):
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="activity_per_opportunity",
                object_name="Task/Event",
                message="Activities per opportunity are outside the expected band.",
            )
        )

    if not (8.0 <= summary["avg_stage_transition_days"] <= 120.0):
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="stage_duration_distribution",
                object_name="OpportunityHistory",
                message="Average stage transition timing looks unrealistic.",
            )
        )

    regional_distribution = summary["regional_distribution"]
    target_distribution = {"North America": 0.42, "EMEA": 0.26, "APAC": 0.22, "LATAM": 0.10}
    for region, target in target_distribution.items():
        observed = float(regional_distribution.get(region, 0.0))
        if abs(observed - target) > 0.12:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    rule="regional_distribution",
                    object_name="Account",
                    message=f"Regional distribution for {region} deviates materially from the configured target mix.",
                )
            )
            break

    open_stage_share = opportunities["StageName"].value_counts(normalize=True).to_dict()
    if open_stage_share.get("Closed Won", 0) + open_stage_share.get("Closed Lost", 0) < 0.18:
        issues.append(
            ValidationIssue(
                severity="warning",
                rule="opportunity_stage_distribution",
                object_name="Opportunity",
                message="Closed opportunity share is low relative to a two-year historical dataset.",
            )
        )
    if not leads.empty and (leads["Status"].eq("Closed - Converted").mean() > leads["IsConverted"].mean() + 0.001):
        issues.append(
            ValidationIssue(
                severity="error",
                rule="conversion_funnel_consistency",
                object_name="Lead",
                message="Lead status indicates more conversions than the actual converted flag count.",
            )
        )
    return issues


def _validate_reproducibility(bundle: DatasetBundle) -> list[ValidationIssue]:
    manifest = bundle.manifest
    if manifest is None:
        return [
            ValidationIssue(
                severity="warning",
                rule="reproducibility",
                object_name="Manifest",
                message="Manifest missing, so deterministic regeneration could not be checked.",
            )
        ]
    ctx = GenerationContext(rows=manifest.rows, seed=manifest.seed, as_of_date=datetime.fromisoformat(manifest.as_of_date).date(), config_path=manifest.config_path)
    regenerated = SalesforceDatasetGenerator(ctx).generate()
    if regenerated.manifest and regenerated.manifest.dataset_hash == manifest.dataset_hash:
        return []
    return [
        ValidationIssue(
            severity="error",
            rule="reproducibility",
            object_name="Manifest",
            message="Regenerated dataset hash does not match the saved manifest hash for the same seed.",
        )
    ]
