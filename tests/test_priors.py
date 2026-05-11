from synthetic_sf.context import GenerationContext


def test_priors_load_from_yaml() -> None:
    ctx = GenerationContext(rows=25, seed=7)
    assert "lead_to_mql_conversion" in ctx.priors.priors
    assert ctx.priors.get("sales_cycle_duration").distribution == "lognormal"
    assert ctx.priors.params("buying_committee_size")["base_lambda"] == 2.0
