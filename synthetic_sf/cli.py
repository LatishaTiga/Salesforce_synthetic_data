from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import typer

from synthetic_sf.context import GenerationContext
from synthetic_sf.generators.dataset import SalesforceDatasetGenerator
from synthetic_sf.io import export_bundle, load_bundle
from synthetic_sf.profiling import build_profile
from synthetic_sf.tuning import build_tuning_recommendations, write_tuning_recommendations
from synthetic_sf.validators.rules import validate_bundle

app = typer.Typer(help="Synthetic Salesforce CRM dataset generator")


@app.command()
def generate(
    rows: int = typer.Option(100, min=10, help="Approximate rows per major object."),
    seed: int = typer.Option(42, help="Random seed for deterministic generation."),
    as_of: str = typer.Option("2026-05-11", help="As-of date for the historical snapshot."),
    output_dir: str = typer.Option("outputs/latest", help="Destination folder."),
    formats: str = typer.Option("csv,parquet,sqlite", help="Comma-separated export formats."),
) -> None:
    ctx = GenerationContext(rows=rows, seed=seed, as_of_date=date.fromisoformat(as_of))
    bundle = SalesforceDatasetGenerator(ctx).generate()
    export_bundle(bundle, output_dir, tuple(part.strip() for part in formats.split(",") if part.strip()))
    typer.echo(f"Generated dataset at {output_dir}")
    typer.echo(json.dumps(bundle.manifest.object_counts, indent=2))


@app.command()
def validate(
    input_dir: str = typer.Option("outputs/latest", help="Dataset folder to validate."),
    strict: bool = typer.Option(False, help="Fail on warnings as well as errors."),
    verify_reproducibility: bool = typer.Option(True, help="Regenerate using the saved seed and compare hashes."),
) -> None:
    bundle = load_bundle(input_dir)
    report = validate_bundle(bundle, strict=strict, verify_reproducibility=verify_reproducibility)
    typer.echo(report.model_dump_json(indent=2))
    if strict and not report.strict_valid:
        raise typer.Exit(code=1)
    if not strict and not report.valid:
        raise typer.Exit(code=1)


@app.command()
def export(
    export_format: str = typer.Argument(..., help="csv, parquet, sqlite, or all"),
    input_dir: str = typer.Option("outputs/latest", help="Source dataset folder."),
    output_dir: str = typer.Option("outputs/latest", help="Destination folder."),
) -> None:
    bundle = load_bundle(input_dir)
    formats = ("csv", "parquet", "sqlite") if export_format == "all" else (export_format,)
    export_bundle(bundle, output_dir, formats)
    typer.echo(f"Exported {export_format} to {output_dir}")


@app.command()
def profile(input_dir: str = typer.Option("outputs/latest", help="Dataset folder to profile.")) -> None:
    bundle = load_bundle(input_dir)
    typer.echo(json.dumps(build_profile(bundle), indent=2, default=str))


@app.command("tune-priors")
def tune_priors(
    input_dir: str = typer.Option("outputs/latest", help="Dataset folder to analyze."),
    output_path: str = typer.Option("outputs/tuned_priors.yaml", help="Where to write recommendations."),
) -> None:
    bundle = load_bundle(input_dir)
    manifest = bundle.manifest
    priors = GenerationContext(
        rows=manifest.rows if manifest else 100,
        seed=manifest.seed if manifest else 42,
        as_of_date=date.fromisoformat(manifest.as_of_date) if manifest else date(2026, 5, 11),
        config_path=Path(manifest.config_path) if manifest else Path("configs/priors.yaml"),
    ).priors
    payload = build_tuning_recommendations(bundle, priors)
    destination = write_tuning_recommendations(payload, output_path)
    typer.echo(f"Wrote tuning recommendations to {destination}")
