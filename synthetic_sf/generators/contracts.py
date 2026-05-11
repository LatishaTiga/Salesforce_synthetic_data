from __future__ import annotations

from datetime import timedelta

import pandas as pd


def generate_contracts(ctx, opportunities: pd.DataFrame) -> pd.DataFrame:
    won = opportunities[opportunities["IsWon"]].copy()
    if won.empty:
        return pd.DataFrame(columns=["Id", "AccountId", "Status", "ContractTermMonths", "StartDate", "EndDate", "ContractType"])

    records = []
    for opp in won.to_dict("records"):
        start = pd.Timestamp(opp["CloseDate"]) + pd.to_timedelta(int(ctx.rng.integers(5, 35)), unit="D")
        term = int(ctx.rng.choice([12, 24, 36], p=[0.56, 0.28, 0.16]))
        end = start + pd.DateOffset(months=term)
        if start.date() > ctx.as_of_date:
            status = "Draft"
        elif start.date() <= ctx.as_of_date <= end.date():
            status = "Activated"
        else:
            status = "Activated"
        contract_type = {
            "New Business": "Implementation SOW",
            "Existing Business": "Managed Services Order Form",
            "Add-On Business": "Expansion SOW",
            "Renewal": "Renewal Amendment",
        }[opp["Type"]]
        contract_count = 1
        if opp["Type"] == "New Business":
            contract_count += 1
        elif opp["Type"] == "Existing Business":
            contract_count += 1
        elif opp["Type"] == "Add-On Business":
            contract_count += 1 if opp["Amount"] >= 275_000 and ctx.rng.random() < 0.62 else 0
        elif opp["Type"] == "Renewal":
            contract_count += 1 if ctx.rng.random() < 0.86 else 0
        if opp["Amount"] >= 1_200_000 and ctx.rng.random() < 0.60:
            contract_count += 1
        for contract_index in range(contract_count):
            extra_type = contract_type
            extra_term = term
            if contract_index == 1 and opp["Type"] == "New Business":
                extra_type = "Managed Services Order Form"
                extra_term = int(ctx.rng.choice([12, 24], p=[0.72, 0.28]))
            elif contract_index == 1 and opp["Type"] == "Existing Business":
                extra_type = "Technical Support Addendum"
                extra_term = 12
            elif contract_index >= 2:
                extra_type = "Expansion SOW"
                extra_term = 12
            extra_end = start + pd.DateOffset(months=extra_term)
            records.append(
                {
                    "Id": ctx.id_factory.generate("800"),
                    "AccountId": opp["AccountId"],
                    "Status": status if ctx.rng.random() > 0.08 else "InApproval",
                    "ContractTermMonths": extra_term,
                    "StartDate": start.date(),
                    "EndDate": extra_end.date(),
                    "ContractType": extra_type,
                }
            )
    return pd.DataFrame(records).sort_values("StartDate").reset_index(drop=True)
