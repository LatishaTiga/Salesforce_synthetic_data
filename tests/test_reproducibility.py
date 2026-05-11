from synthetic_sf.context import GenerationContext
from synthetic_sf.generators.dataset import SalesforceDatasetGenerator


def test_seeded_generation_is_reproducible() -> None:
    first = SalesforceDatasetGenerator(GenerationContext(rows=20, seed=99)).generate()
    second = SalesforceDatasetGenerator(GenerationContext(rows=20, seed=99)).generate()
    assert first.manifest is not None
    assert second.manifest is not None
    assert first.manifest.dataset_hash == second.manifest.dataset_hash
