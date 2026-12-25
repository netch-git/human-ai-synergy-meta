#!/usr/bin/env python3
"""
01_fetch_eurostat_oecd.py — Fetch Eurostat isoc_eb_ain2 enterprise AI adoption panel.

Enforces unit=PC_ENT (percentage of enterprises) to prevent double-counting across
units, and separates aggregate geographies (EU27_2020, EA) from individual countries
in sector-year summary tables. Supports --offline-fixture for deterministic offline tests.
"""

from __future__ import annotations

import argparse
import itertools
from pathlib import Path
from typing import Any, Dict, Iterable, List

import numpy as np
import pandas as pd
import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "search_config.yaml"
DEFAULT_AGGREGATE_GEOS = ("EU27_2020", "EA")
DEFAULT_UNIT = "PC_ENT"


def load_config(config_path: Path = DEFAULT_CONFIG) -> Dict[str, Any]:
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def parse_jsonstat_to_df(payload: Dict[str, Any]) -> pd.DataFrame:
    """Parse Eurostat JSON-stat 2.0 payload into a tidy DataFrame."""
    dim_ids: List[str] = list(payload["id"])
    dimensions: Dict[str, Any] = payload["dimension"]
    values_raw = payload.get("value", {})

    dim_codes: List[List[str]] = []
    for dim_id in dim_ids:
        cat_index = dimensions[dim_id]["category"]["index"]
        if isinstance(cat_index, dict):
            ordered = [code for code, _ in sorted(cat_index.items(), key=lambda kv: kv[1])]
        else:
            ordered = list(cat_index)
        dim_codes.append(ordered)

    if isinstance(values_raw, list):
        val_map = {idx: v for idx, v in enumerate(values_raw) if v is not None}
    else:
        val_map = {int(k): v for k, v in values_raw.items() if v is not None}

    rows: List[Dict[str, Any]] = []
    for flat_idx, combo in enumerate(itertools.product(*dim_codes)):
        if flat_idx not in val_map:
            continue
        row = dict(zip(dim_ids, combo))
        row["ai_adoption_pct"] = float(val_map[flat_idx])
        rows.append(row)

    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(
            columns=["country_iso3", "year", "nace_code", "indic_is", "unit", "size_emp", "ai_adoption_pct"]
        )

    rename_map = {
        "geo": "country_iso3",
        "time": "year",
        "nace_r2": "nace_code",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
    if "year" in df.columns:
        df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    return df


def build_offline_fixture() -> pd.DataFrame:
    """Create a small deterministic fixture panel for offline verification only."""
    records = [
        ("EU27_2020", 2021, "C", "E_AI_TANY", "PC_ENT", "GE10", 6.9),
        ("EU27_2020", 2023, "C", "E_AI_TANY", "PC_ENT", "GE10", 7.8),
        ("EU27_2020", 2024, "C", "E_AI_TANY", "PC_ENT", "GE10", 13.5),
        ("EU27_2020", 2025, "C", "E_AI_TANY", "PC_ENT", "GE10", 18.2),
        ("EU27_2020", 2021, "J", "E_AI_TANY", "PC_ENT", "GE10", 25.0),
        ("EU27_2020", 2023, "J", "E_AI_TANY", "PC_ENT", "GE10", 29.4),
        ("EU27_2020", 2024, "J", "E_AI_TANY", "PC_ENT", "GE10", 41.2),
        ("EU27_2020", 2025, "J", "E_AI_TANY", "PC_ENT", "GE10", 48.6),
        ("EU27_2020", 2024, "M", "E_AI_TANY", "PC_ENT", "GE10", 22.8),
        ("EU27_2020", 2025, "M", "E_AI_TANY", "PC_ENT", "GE10", 29.1),
        ("EU27_2020", 2024, "G", "E_AI_TANY", "PC_ENT", "GE10", 10.7),
        ("EU27_2020", 2025, "G", "E_AI_TANY", "PC_ENT", "GE10", 14.4),
        ("DE", 2024, "J", "E_AI_TANY", "PC_ENT", "GE10", 45.1),
        ("DE", 2025, "J", "E_AI_TANY", "PC_ENT", "GE10", 52.3),
        ("FR", 2024, "M", "E_AI_TANY", "PC_ENT", "GE10", 19.6),
        ("NL", 2024, "J", "E_AI_TANY", "PC_ENT", "GE10", 49.0),
    ]
    return pd.DataFrame(
        records,
        columns=["country_iso3", "year", "nace_code", "indic_is", "unit", "size_emp", "ai_adoption_pct"],
    )


def fetch_eurostat_panel(cfg: Dict[str, Any], mode: str = "pilot", timeout: int = 60) -> pd.DataFrame:
    src_cfg = cfg["macro_open_data"]["sources"]["eurostat_isoc_eb_ain2"]
    endpoint = src_cfg["api_endpoint"]
    params: List[tuple[str, str]] = [
        ("format", "JSON"),
        ("lang", "EN"),
        ("indic_is", src_cfg.get("default_indicator", "E_AI_TANY")),
        ("unit", src_cfg.get("default_unit", DEFAULT_UNIT)),
        ("size_emp", src_cfg.get("default_size_emp", "GE10")),
    ]
    if mode == "pilot":
        for geo in src_cfg.get("pilot_geos", ["EU27_2020", "DE", "FR"]):
            params.append(("geo", geo))
    response = requests.get(endpoint, params=params, timeout=timeout)
    response.raise_for_status()
    return parse_jsonstat_to_df(response.json())


def summarize_by_sector(
    df: pd.DataFrame,
    aggregate_geos: Iterable[str] = DEFAULT_AGGREGATE_GEOS,
    target_unit: str = DEFAULT_UNIT,
) -> pd.DataFrame:
    """Summarize Eurostat panel by NACE sector and year without double-counting units or aggregates."""
    cols = [
        "nace_code",
        "year",
        "n_countries",
        "mean_ai_adoption_pct",
        "median_ai_adoption_pct",
        "eu27_ai_adoption_pct",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    work = df.copy()
    if "unit" in work.columns and target_unit in set(work["unit"].dropna()):
        work = work[work["unit"] == target_unit].copy()

    agg_set = set(aggregate_geos)

    # Extract EU27_2020 reference benchmark separately
    eu27_rows = work[work["country_iso3"] == "EU27_2020"]
    if not eu27_rows.empty:
        eu27_ref = (
            eu27_rows.groupby(["nace_code", "year"], dropna=True)["ai_adoption_pct"]
            .mean()
            .reset_index()
            .rename(columns={"ai_adoption_pct": "eu27_ai_adoption_pct"})
        )
        eu27_ref["eu27_ai_adoption_pct"] = eu27_ref["eu27_ai_adoption_pct"].round(2)
    else:
        eu27_ref = pd.DataFrame(columns=["nace_code", "year", "eu27_ai_adoption_pct"])

    # Compute cross-country stats strictly over non-aggregate country codes
    countries_only = work[~work["country_iso3"].isin(agg_set)].copy()
    if not countries_only.empty:
        country_summary = (
            countries_only.drop_duplicates(subset=["country_iso3", "nace_code", "year"])
            .groupby(["nace_code", "year"], dropna=True)["ai_adoption_pct"]
            .agg(n_countries="count", mean_ai_adoption_pct="mean", median_ai_adoption_pct="median")
            .reset_index()
        )
        country_summary["mean_ai_adoption_pct"] = country_summary["mean_ai_adoption_pct"].round(2)
        country_summary["median_ai_adoption_pct"] = country_summary["median_ai_adoption_pct"].round(2)
    else:
        country_summary = pd.DataFrame(
            columns=["nace_code", "year", "n_countries", "mean_ai_adoption_pct", "median_ai_adoption_pct"]
        )

    if country_summary.empty and eu27_ref.empty:
        return pd.DataFrame(columns=cols)

    merged = country_summary.merge(eu27_ref, on=["nace_code", "year"], how="outer")
    merged["n_countries"] = merged["n_countries"].fillna(0).astype(int)
    for col in ["mean_ai_adoption_pct", "median_ai_adoption_pct", "eu27_ai_adoption_pct"]:
        if col not in merged.columns:
            merged[col] = np.nan
    return merged[cols].sort_values(["nace_code", "year"]).reset_index(drop=True)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch Eurostat isoc_eb_ain2 AI adoption panel.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--mode", choices=["pilot", "full"], default="pilot")
    parser.add_argument("--offline-fixture", action="store_true", help="Use deterministic synthetic fixture.")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    src_cfg = cfg["macro_open_data"]["sources"]["eurostat_isoc_eb_ain2"]
    target_unit = str(src_cfg.get("default_unit", DEFAULT_UNIT))
    agg_geos = tuple(src_cfg.get("aggregate_geos", DEFAULT_AGGREGATE_GEOS))

    if args.offline_fixture:
        df = build_offline_fixture()
        source_label = "offline_fixture"
    else:
        df = fetch_eurostat_panel(cfg, mode=args.mode)
        source_label = f"eurostat_live_{args.mode}"

    panel_path = args.output_dir / "data" / "processed" / "eurostat_isoc_eb_ain2_panel.csv"
    table_path = args.output_dir / "audited_outputs" / "tables" / "table_s1_eurostat_ai_adoption.csv"
    panel_path.parent.mkdir(parents=True, exist_ok=True)
    table_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(panel_path, index=False)
    summary = summarize_by_sector(df, aggregate_geos=agg_geos, target_unit=target_unit)
    summary.to_csv(table_path, index=False)

    print(f"[{source_label}] Saved {len(df)} rows (unit={target_unit}) -> {panel_path}")
    print(f"[{source_label}] Saved {len(summary)} summary rows -> {table_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
