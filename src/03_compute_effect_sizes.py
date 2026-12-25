#!/usr/bin/env python3
"""
03_compute_effect_sizes.py — Dual-baseline Hedges' g, Cohen's kappa, and NACE panel merge.

Computes:
- Synergy effect size: Human+AI vs. max(Human, AI)
- Augmentation effect size: Human+AI vs. Human-only
- Intra-rater reliability (Cohen's kappa)
- NACE Rev. 2 sector mapping with explicit 'UNASSIGNED' fallback
- Left-merge with Eurostat isoc_eb_ain2 panel on (country_iso3, year, nace_code)
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "search_config.yaml"


def hedges_j(df: float) -> float:
    """Small-sample bias correction factor J(df)."""
    if df <= 1:
        raise ValueError(f"Degrees of freedom must be > 1, got {df}")
    return 1.0 - (3.0 / (4.0 * df - 1.0))


def hedges_g_and_var(
    m1: float, sd1: float, n1: int, m2: float, sd2: float, n2: int
) -> Tuple[float, float]:
    """Compute small-sample corrected Hedges' g (group1 - group2) and its sampling variance."""
    if n1 < 2 or n2 < 2:
        raise ValueError(f"Sample sizes must be >= 2, got n1={n1}, n2={n2}")
    if sd1 < 0 or sd2 < 0:
        raise ValueError("Standard deviations must be non-negative")
    df = n1 + n2 - 2
    pooled_var = (((n1 - 1) * (sd1 ** 2)) + ((n2 - 1) * (sd2 ** 2))) / df
    pooled_sd = math.sqrt(pooled_var)
    if pooled_sd == 0.0:
        raise ValueError("Pooled standard deviation is zero")
    d = (m1 - m2) / pooled_sd
    j = hedges_j(df)
    g = j * d
    var_d = (n1 + n2) / (n1 * n2) + (d ** 2) / (2.0 * (n1 + n2))
    var_g = (j ** 2) * var_d
    return float(g), float(var_g)


def compute_cohens_kappa(y1: Iterable[Any], y2: Iterable[Any]) -> float:
    """Compute unweighted Cohen's kappa between two binary/categorical coding vectors."""
    a = list(y1)
    b = list(y2)
    if len(a) != len(b) or len(a) == 0:
        raise ValueError("Input vectors must be non-empty and equal length")
    n = len(a)
    labels = sorted(set(a) | set(b))
    p_o = sum(1 for x, y in zip(a, b) if x == y) / n
    p_e = sum((a.count(lbl) / n) * (b.count(lbl) / n) for lbl in labels)
    if abs(1.0 - p_e) < 1e-12:
        return 1.0 if abs(p_o - 1.0) < 1e-12 else 0.0
    return float((p_o - p_e) / (1.0 - p_e))


def map_domain_to_nace(domain: str, mapping_dict: Dict[str, str]) -> str:
    """Map an experimental task domain keyword to NACE Rev. 2 code or 'UNASSIGNED'."""
    if not domain or not isinstance(domain, str):
        return "UNASSIGNED"
    key = domain.strip().lower()
    if key in mapping_dict:
        return str(mapping_dict[key])
    for pattern, code in mapping_dict.items():
        if pattern.lower() in key:
            return str(code)
    return "UNASSIGNED"


DEFAULT_COVERED_NACE_SECTIONS = frozenset({"C", "D", "E", "F", "G", "H", "I", "J", "L", "M", "N"})


def compute_dual_baselines(
    df: pd.DataFrame,
    mapping_dict: Dict[str, str] | None = None,
    covered_nace_sections: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Add dual-baseline Hedges' g columns (synergy & augmentation), NACE mapping, and Eurostat scope flag."""
    out = df.copy()
    mapping_dict = mapping_dict or {}
    covered_set = set(covered_nace_sections) if covered_nace_sections is not None else set(DEFAULT_COVERED_NACE_SECTIONS)

    g_syn: List[float] = []
    v_syn: List[float] = []
    g_aug: List[float] = []
    v_aug: List[float] = []
    ai_sup: List[int] = []
    best_agent: List[str] = []
    nace_codes: List[str] = []

    for row in out.itertuples(index=False):
        pre_gs = getattr(row, "g_synergy_precomputed", None)
        pre_vs = getattr(row, "var_synergy_precomputed", None)
        pre_ga = getattr(row, "g_augmentation_precomputed", None)
        pre_va = getattr(row, "var_augmentation_precomputed", None)
        pre_sup = getattr(row, "ai_superior_precomputed", None)

        has_pre = (
            pre_gs is not None and pre_vs is not None
            and pre_ga is not None and pre_va is not None
            and pd.notna(pre_gs) and pd.notna(pre_vs)
            and pd.notna(pre_ga) and pd.notna(pre_va)
            and str(pre_gs).strip() != "" and str(pre_vs).strip() != ""
        )

        if has_pre:
            gs, vs = float(pre_gs), float(pre_vs)
            ga, va = float(pre_ga), float(pre_va)
            if pre_sup is not None and pd.notna(pre_sup) and str(pre_sup).strip() != "":
                sup_flag = int(float(pre_sup))
            else:
                sup_flag = 1 if float(row.mean_ai) > float(row.mean_human) else 0
            ai_sup.append(sup_flag)
            best_agent.append("AI" if sup_flag == 1 else "Human")
        else:
            mh, sdh, nh = float(row.mean_human), float(row.sd_human), int(row.n_human)
            ma, sda, na = float(row.mean_ai), float(row.sd_ai), int(row.n_ai)
            mc, sdc, nc = float(row.mean_collab), float(row.sd_collab), int(row.n_collab)

            if ma > mh:
                ai_sup.append(1)
                best_agent.append("AI")
                gs, vs = hedges_g_and_var(mc, sdc, nc, ma, sda, na)
            else:
                ai_sup.append(0)
                best_agent.append("Human")
                gs, vs = hedges_g_and_var(mc, sdc, nc, mh, sdh, nh)

            ga, va = hedges_g_and_var(mc, sdc, nc, mh, sdh, nh)

        g_syn.append(gs)
        v_syn.append(vs)
        g_aug.append(ga)
        v_aug.append(va)

        existing_nace = str(getattr(row, "nace_code", "") or "").strip()
        if existing_nace and existing_nace.lower() != "nan":
            nace_codes.append(existing_nace)
        else:
            nace_codes.append(map_domain_to_nace(str(getattr(row, "domain", "")), mapping_dict))

    out["ai_superior"] = ai_sup
    out["best_standalone_agent"] = best_agent
    out["g_synergy"] = np.round(g_syn, 6)
    out["var_synergy"] = np.round(v_syn, 6)
    out["g_augmentation"] = np.round(g_aug, 6)
    out["var_augmentation"] = np.round(v_aug, 6)
    out["nace_code"] = nace_codes
    out["nace_in_eurostat_scope"] = [code in covered_set for code in nace_codes]
    return out


def merge_eurostat_panel(studies_df: pd.DataFrame, eurostat_df: pd.DataFrame) -> pd.DataFrame:
    """Merge Eurostat isoc_eb_ain2 AI adoption rates onto coded studies."""
    if eurostat_df.empty:
        out = studies_df.copy()
        out["ai_adoption_pct"] = np.nan
        return out

    studies = studies_df.copy()
    for col in ("country_iso3", "nace_code"):
        if col not in studies.columns:
            studies[col] = ""
        studies[col] = studies[col].astype("string").fillna("").astype(str).str.strip()
        studies.loc[studies[col].str.lower() == "nan", col] = ""
    studies["year"] = pd.to_numeric(studies.get("year"), errors="coerce").astype("Int64")

    euro = eurostat_df.copy()
    if "indic_is" in euro.columns:
        euro = euro[euro["indic_is"] == "E_AI_TANY"] if "E_AI_TANY" in set(euro["indic_is"]) else euro
    if "unit" in euro.columns:
        euro = euro[euro["unit"] == "PC_ENT"] if "PC_ENT" in set(euro["unit"]) else euro
    if "size_emp" in euro.columns:
        euro = euro[euro["size_emp"] == "GE10"] if "GE10" in set(euro["size_emp"]) else euro
    for col in ("country_iso3", "nace_code"):
        if col not in euro.columns:
            euro[col] = ""
        euro[col] = euro[col].astype("string").fillna("").astype(str).str.strip()
    euro["year"] = pd.to_numeric(euro.get("year"), errors="coerce").astype("Int64")

    sector_year = (
        euro[~euro["country_iso3"].isin({"EU27_2020", "EA"})]
        .groupby(["nace_code", "year"], dropna=True)["ai_adoption_pct"]
        .mean()
        .reset_index()
        .rename(columns={"ai_adoption_pct": "eu_sector_ai_adoption_pct"})
    )
    merged = studies.merge(
        euro[["country_iso3", "year", "nace_code", "ai_adoption_pct"]].drop_duplicates(
            subset=["country_iso3", "year", "nace_code"]
        ),
        on=["country_iso3", "year", "nace_code"],
        how="left",
    )
    merged = merged.merge(sector_year, on=["nace_code", "year"], how="left")
    merged["ai_adoption_pct"] = merged["ai_adoption_pct"].fillna(merged["eu_sector_ai_adoption_pct"])
    return merged.drop(columns=["eu_sector_ai_adoption_pct"])


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute dual-baseline Hedges' g and merge Eurostat panel.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--input", type=Path, default=REPO_ROOT / "data" / "raw" / "coded_studies.csv")
    parser.add_argument(
        "--eurostat",
        type=Path,
        default=REPO_ROOT / "data" / "processed" / "eurostat_isoc_eb_ain2_panel.csv",
    )
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    mapping_dict = cfg.get("nace_domain_mapping", {})
    covered_nace = (
        cfg.get("macro_open_data", {})
        .get("sources", {})
        .get("eurostat_isoc_eb_ain2", {})
        .get("covered_nace_sections", list(DEFAULT_COVERED_NACE_SECTIONS))
    )

    if not args.input.exists():
        raise FileNotFoundError(
            f"Coded study file not found: {args.input}. "
            "Populate protocol/coding_template.csv and save it to data/raw/coded_studies.csv."
        )

    raw_df = pd.read_csv(args.input)
    if raw_df.empty:
        raise ValueError(f"Input CSV is empty: {args.input}")

    df = compute_dual_baselines(raw_df, mapping_dict=mapping_dict, covered_nace_sections=covered_nace)
    euro_df = pd.read_csv(args.eurostat) if args.eurostat.exists() else pd.DataFrame()
    merged = merge_eurostat_panel(df, euro_df)

    out_path = args.output_dir / "data" / "processed" / "effect_sizes_merged.csv"
    rel_path = args.output_dir / "audited_outputs" / "tables" / "table_s2_coding_reliability.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rel_path.parent.mkdir(parents=True, exist_ok=True)

    merged.to_csv(out_path, index=False)

    if {"coder1_include", "coder2_recheck_include"}.issubset(merged.columns):
        valid = merged.dropna(subset=["coder1_include", "coder2_recheck_include"])
        kappa = compute_cohens_kappa(valid["coder1_include"], valid["coder2_recheck_include"]) if len(valid) else np.nan
        n_recheck = len(valid)
    else:
        kappa = np.nan
        n_recheck = 0

    rel_df = pd.DataFrame(
        [
            {
                "n_effects_total": len(merged),
                "n_unique_studies": merged["study_id"].nunique() if "study_id" in merged.columns else len(merged),
                "n_recheck_items": n_recheck,
                "cohens_kappa": round(float(kappa), 4) if pd.notna(kappa) else np.nan,
                "n_unassigned_nace": int((merged["nace_code"] == "UNASSIGNED").sum()),
                "n_eurostat_in_scope": int(merged["nace_in_eurostat_scope"].sum()),
            }
        ]
    )
    rel_df.to_csv(rel_path, index=False)

    print(f"Saved {len(merged)} effect sizes -> {out_path}")
    print(f"Saved reliability summary -> {rel_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
