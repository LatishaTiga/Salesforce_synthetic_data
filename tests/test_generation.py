from synthetic_sf.context import GenerationContext
from synthetic_sf.generators.dataset import SalesforceDatasetGenerator


def test_generation_returns_expected_tables() -> None:
    ctx = GenerationContext(rows=25, seed=42)
    bundle = SalesforceDatasetGenerator(ctx).generate()
    expected = {
        "Account",
        "Lead",
        "Contact",
        "User",
        "Opportunity",
        "OpportunityContactRole",
        "OpportunityHistory",
        "Task",
        "Event",
        "Case",
        "Campaign",
        "CampaignMember",
        "Contract",
    }
    assert expected.issubset(bundle.tables.keys())
    assert len(bundle.tables["Account"]) >= 25
    assert len(bundle.tables["Lead"]) >= ctx.lead_target
    assert len(bundle.tables["Opportunity"]) >= max(1, int(ctx.opportunity_target * 0.75))
    assert bundle.manifest is not None


def test_converted_leads_have_conversion_targets() -> None:
    bundle = SalesforceDatasetGenerator(GenerationContext(rows=25, seed=42)).generate()
    leads = bundle.tables["Lead"]
    converted = leads[leads["IsConverted"] == True]
    assert not converted.empty
    assert converted["ConvertedAccountId"].notna().all()
    assert converted["ConvertedContactId"].notna().all()
    assert converted["ConvertedOpportunityId"].notna().all()


def test_medium_scale_targets_align_with_account_anchor() -> None:
    ctx = GenerationContext(rows=500, seed=42)
    assert ctx.account_rows == 500
    assert 40 <= ctx.user_rows <= 70
    assert 8_000 <= ctx.lead_target <= 15_000
    assert 3_000 <= ctx.contact_target <= 7_000
    assert 2_000 <= ctx.opportunity_target <= 5_000
