from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

from synthetic_sf.schemas.models import DatasetBundle, Manifest
from synthetic_sf.schemas.sqlalchemy_schema import metadata


def export_bundle(bundle: DatasetBundle, output_dir: str | Path, formats: tuple[str, ...] = ("csv", "parquet", "sqlite")) -> Path:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    if "csv" in formats:
        csv_dir = destination / "csv"
        csv_dir.mkdir(exist_ok=True)
        for name, frame in bundle.tables.items():
            frame.to_csv(csv_dir / f"{name}.csv", index=False)

    if "parquet" in formats:
        parquet_dir = destination / "parquet"
        parquet_dir.mkdir(exist_ok=True)
        for name, frame in bundle.tables.items():
            frame.to_parquet(parquet_dir / f"{name}.parquet", index=False)

    if "sqlite" in formats:
        db_path = destination / "salesforce.db"
        engine = create_engine(f"sqlite:///{db_path}")
        metadata.create_all(engine)
        for name, frame in bundle.tables.items():
            frame.to_sql(name, engine, if_exists="replace", index=False)

    if bundle.manifest is not None:
        (destination / "manifest.json").write_text(bundle.manifest.model_dump_json(indent=2))

    return destination


def load_bundle(input_dir: str | Path) -> DatasetBundle:
    source = Path(input_dir)
    tables: dict[str, pd.DataFrame] = {}

    if (source / "csv").exists():
        for path in sorted((source / "csv").glob("*.csv")):
            tables[path.stem] = pd.read_csv(path, keep_default_na=False, na_values=[""])
    elif (source / "parquet").exists():
        for path in sorted((source / "parquet").glob("*.parquet")):
            tables[path.stem] = pd.read_parquet(path)
    else:
        raise FileNotFoundError(f"No csv/ or parquet/ directory found in {source}")

    manifest = None
    manifest_path = source / "manifest.json"
    if manifest_path.exists():
        manifest = Manifest.model_validate_json(manifest_path.read_text())

    return DatasetBundle(tables=tables, manifest=manifest, output_dir=source)
