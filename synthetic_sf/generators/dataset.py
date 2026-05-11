from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256

import numpy as np
import pandas as pd

from synthetic_sf.context import GenerationContext
from synthetic_sf.generators.accounts import generate_accounts, generate_contacts
from synthetic_sf.generators.activities import generate_activities
from synthetic_sf.generators.campaigns import generate_campaigns
from synthetic_sf.generators.cases import generate_cases, update_account_health
from synthetic_sf.generators.contracts import generate_contracts
from synthetic_sf.generators.leads import generate_leads
from synthetic_sf.generators.opportunities import append_renewal_opportunities, generate_opportunities
from synthetic_sf.generators.users import generate_users
from synthetic_sf.schemas.models import DatasetBundle, Manifest
from synthetic_sf.utils.dirty_data import inject_dirty_data


class SalesforceDatasetGenerator:
    def __init__(self, ctx: GenerationContext) -> None:
        self.ctx = ctx

    def generate(self) -> DatasetBundle:
        users = generate_users(self.ctx)
        campaigns = generate_campaigns(self.ctx)
        accounts, account_regions, account_profile = generate_accounts(self.ctx, users)
        leads, campaign_members, lead_to_account = generate_leads(self.ctx, campaigns, users, accounts, account_profile)
        contacts, lead_to_contact, account_contacts = generate_contacts(self.ctx, accounts, account_profile, leads, lead_to_account)
        opp_artifacts = generate_opportunities(
            self.ctx,
            accounts,
            account_profile,
            contacts,
            leads,
            campaigns,
            users,
            lead_to_account,
            lead_to_contact,
            account_contacts,
        )
        contracts = generate_contracts(self.ctx, opp_artifacts.opportunities)
        cases = generate_cases(self.ctx, accounts, account_profile, contracts, opp_artifacts.opportunities, account_regions)
        accounts = update_account_health(accounts, cases, contracts, opp_artifacts.opportunities)
        opportunities, opportunity_history, opportunity_contact_roles = append_renewal_opportunities(
            self.ctx,
            opp_artifacts.opportunities,
            opp_artifacts.history,
            opp_artifacts.contact_roles,
            accounts,
            account_profile,
            contracts,
            account_contacts,
            users,
        )
        tasks, events = generate_activities(
            self.ctx,
            opportunities,
            opportunity_contact_roles,
            accounts,
            account_profile,
            users,
            account_regions,
        )

        leads = leads.copy()
        for lead_id, account_id in lead_to_account.items():
            leads.loc[leads["Id"] == lead_id, "ConvertedAccountId"] = account_id
        for lead_id, contact_id in lead_to_contact.items():
            leads.loc[leads["Id"] == lead_id, "ConvertedContactId"] = contact_id
        for lead_id, opp_id in opp_artifacts.lead_opportunity_map.items():
            leads.loc[leads["Id"] == lead_id, "ConvertedOpportunityId"] = opp_id

        contact_campaign_members = []
        for lead in leads[leads["IsConverted"] & leads["_CampaignId"].notna()].to_dict("records"):
            contact_id = lead_to_contact.get(lead["Id"])
            if contact_id:
                contact_campaign_members.append(
                    {
                        "CampaignId": lead["_CampaignId"],
                        "LeadId": None,
                        "ContactId": contact_id,
                        "Status": "Responded",
                    }
                )
        if not contacts.empty and not campaigns.empty:
            sampled_contacts = contacts.sample(
                n=min(len(contacts), max(int(self.ctx.contact_target * 0.72), 1)),
                random_state=self.ctx.seed,
            ).to_dict("records")
            campaign_ids = campaigns["Id"].tolist()
            for contact in sampled_contacts:
                touch_count = int(np.clip(self.ctx.rng.poisson(2.6), 1, 5))
                for _ in range(touch_count):
                    contact_campaign_members.append(
                        {
                            "CampaignId": self.ctx.rng.choice(campaign_ids),
                            "LeadId": None,
                            "ContactId": contact["Id"],
                            "Status": self.ctx.rng.choice(["Sent", "Responded", "Attended", "Accepted"]),
                        }
                    )
        campaign_members = pd.concat([campaign_members, pd.DataFrame(contact_campaign_members)], ignore_index=True)
        if not campaign_members.empty and len(campaign_members) > self.ctx.campaign_member_target:
            campaign_members = campaign_members.sample(n=self.ctx.campaign_member_target, random_state=self.ctx.seed).reset_index(drop=True)
        leads = leads.drop(columns=["_CampaignId"])

        tables = {
            "Account": accounts,
            "Lead": leads,
            "Contact": contacts,
            "User": users,
            "Opportunity": opportunities,
            "OpportunityContactRole": opportunity_contact_roles,
            "OpportunityHistory": opportunity_history,
            "Task": tasks,
            "Event": events,
            "Case": cases,
            "Campaign": campaigns,
            "CampaignMember": campaign_members.fillna(value={"LeadId": None, "ContactId": None}),
            "Contract": contracts,
            "_as_of_date": self.ctx.as_of_date,
            "_id_factory": lambda object_name: self.ctx.id_factory.generate(
                {
                    "Account": "001",
                    "Lead": "00Q",
                    "Contact": "003",
                    "User": "005",
                    "Opportunity": "006",
                    "Task": "00T",
                    "Event": "00U",
                    "Case": "500",
                    "Campaign": "701",
                    "Contract": "800",
                }[object_name]
            ),
        }
        tables = inject_dirty_data(tables, self.ctx.rng)
        manifest = Manifest(
            seed=self.ctx.seed,
            rows=self.ctx.rows,
            generated_at=datetime.now(timezone.utc).isoformat(),
            as_of_date=self.ctx.as_of_date.isoformat(),
            config_path=str(self.ctx.config_path),
            object_counts={name: len(frame) for name, frame in tables.items()},
            dataset_hash=self._dataset_hash({k: v for k, v in tables.items() if isinstance(v, pd.DataFrame)}),
        )
        return DatasetBundle(
            tables={name: frame for name, frame in tables.items() if isinstance(frame, pd.DataFrame)},
            manifest=manifest,
        )

    @staticmethod
    def _dataset_hash(tables: dict[str, pd.DataFrame]) -> str:
        digest = sha256()
        for name in sorted(tables):
            digest.update(name.encode("utf-8"))
            digest.update(pd.util.hash_pandas_object(tables[name].fillna(""), index=True).values.tobytes())
        return digest.hexdigest()
