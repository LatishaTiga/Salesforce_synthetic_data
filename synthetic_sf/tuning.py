from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from synthetic_sf.schemas.models import DatasetBundle


def build_tuning_recommendations(bundle: DatasetBundle, priors) -> dict:
    leads = bundle.tables["Lead"]
    opportunities = bundle.tables["Opportunity"]
    ocr = bundle.tables["OpportunityContactRole"]
    tasks = bundle.tables["Task"]

    closed = opportunities[opportunities["IsClosed"] == True]
    observed = {
        "lead_to_mql_conversion": float((leads["Status"].isin(["Working - Contacted", "Closed - Converted"])).mean()) if not leads.empty else 0.0,
        "lead_to_sql_conversion": float(leads["IsConverted"].mean()) if not leads.empty else 0.0,
        "average_sales_cycle_days": float(
            (pd.to_datetime(closed["CloseDate"], format="mixed") - pd.to_datetime(closed["CreatedDate"], format="mixed")).dt.days.mean()
        )
        if not closed.empty
        else 0.0,
        "average_buying_committee_size": float(ocr.groupby("OpportunityId").size().mean()) if not ocr.empty else 0.0,
        "average_touchpoints_per_deal": float(tasks.groupby("WhatId").size().mean()) if not tasks.empty else 0.0,
    }

    recommendations = []
    for prior in priors.priors.values():
        params = dict(prior.parameter_defaults)
        note = "No direct adjustment computed."
        if prior.variable_name == "lead_to_mql_conversion":
            params["alpha"] = round(max(prior.tunable_ranges["alpha"]["min"], min(prior.tunable_ranges["alpha"]["max"], observed["lead_to_mql_conversion"] * 100)), 2)
            params["beta"] = round(max(prior.tunable_ranges["beta"]["min"], min(prior.tunable_ranges["beta"]["max"], (1 - observed["lead_to_mql_conversion"]) * 100)), 2)
            note = "Aligned alpha/beta to observed contacted-or-converted lead share."
        elif prior.variable_name == "sales_cycle_duration":
            observed_days = observed["average_sales_cycle_days"] or 85.0
            params["mu_base"] = round(
                float(max(prior.tunable_ranges["mu_base"]["min"], min(prior.tunable_ranges["mu_base"]["max"], np.log(observed_days)))),
                3,
            )
            note = "Adjusted lognormal mean toward observed closed-deal cycle length."
        elif prior.variable_name == "buying_committee_size":
            params["base_lambda"] = round(max(prior.tunable_ranges["base_lambda"]["min"], min(prior.tunable_ranges["base_lambda"]["max"], observed["average_buying_committee_size"] - 0.5)), 3)
            note = "Moved committee lambda toward observed OCR committee size."
        elif prior.variable_name == "touchpoints_per_deal":
            params["beta0"] = round(max(prior.tunable_ranges["beta0"]["min"], min(prior.tunable_ranges["beta0"]["max"], observed["average_touchpoints_per_deal"] * 0.45)), 3)
            note = "Adjusted base touchpoints to observed activity volume."
        recommendations.append(
            {
                "variable_name": prior.variable_name,
                "distribution": prior.distribution,
                "observed_reference_metrics": observed,
                "recommended_parameter_defaults": params,
                "note": note,
            }
        )

    return {"source_manifest": bundle.manifest.model_dump() if bundle.manifest else None, "recommendations": recommendations}


def write_tuning_recommendations(payload: dict, output_path: str | Path) -> Path:
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(yaml.safe_dump(payload, sort_keys=False))
    return destination
