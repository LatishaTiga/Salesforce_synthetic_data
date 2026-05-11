from synthetic_sf.context import GenerationContext
from synthetic_sf.generators.dataset import SalesforceDatasetGenerator
from synthetic_sf.validators.rules import validate_bundle


def test_generated_bundle_passes_hard_validation() -> None:
    bundle = SalesforceDatasetGenerator(GenerationContext(rows=20, seed=42)).generate()
    report = validate_bundle(bundle, verify_reproducibility=False)
    assert report.valid is True
    assert report.metrics["error_count"] == 0
    assert report.metrics["warning_count"] >= 1
