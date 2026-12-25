#!/usr/bin/env python3
"""
02b_screen_and_seed_coding.py — OpenAlex PRISMA triage & Vaccaro et al. (2024) CSV importer.

Two CLI modes:
1. --screen-openalex <csv> : Excludes retracted records, computes rule-based triage flags
   (3-condition design hint, task type, error exposure, time pressure, LLM era, NACE hint),
   assigns priority_score (0-5), and writes screening_queue.csv + table_s0_screening_triage.csv.
2. --import-vaccaro <csv>  : Maps flexible Vaccaro et al. (2024) benchmark CSV columns into
   protocol/coding_template.csv schema ready for src/03_compute_effect_sizes.py.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "search_config.yaml"

CREATIVE_RE = re.compile(
    r"\b(creat\w+|writing|write|essay|story|design|ideat\w+|brainstorm\w+|art|generat\w+\s+content|copywriting|music|image\s+generation)\b",
    flags=re.I,
)
HUMAN_ALONE_RE = re.compile(
    r"\b(human[\s-]only|human[\s-]alone|humans?\s+alone|solo\s+human|unaided|unassisted|without\s+(?:ai|llm|chatgpt|assistance)|control\s+condition)\b",
    flags=re.I,
)
AI_ALONE_RE = re.compile(
    r"\b(ai[\s-]only|ai[\s-]alone|algorithm[\s-]only|model[\s-]only|standalone\s+ai|(?:ai|llm|model|gpt[\s-]?[345]|chatgpt)\s+alone|either\s+alone|outperform\w*\s+(?:the\s+)?(?:ai|human))\b",
    flags=re.I,
)
COLLAB_RE = re.compile(r"\b(human[\s-]ai|human[\s-]algorithm|ai[\s-]assisted|llm[\s-]assisted|collaborat\w+|teaming|with\s+ai)\b", flags=re.I)
ERROR_RE = re.compile(
    r"\b(error\w*|mistake\w*|wrong|inaccurat\w*|incorrect|faulty|hallucinat\w*|fail(?:s|ed|ure)?|aversion|over[\s-]?reliance|automation\s+bias|mislead\w*)\b",
    flags=re.I,
)
TIME_RE = re.compile(r"\b(time\s+pressure|time\s+limit\w*|time\s+constraint\w*|speed|deadline\w*|timed)\b", flags=re.I)
LLM_RE = re.compile(r"\b(llm|large\s+language\s+model|gpt[\s-]?[345]|chatgpt|claude|gemini|generative\s+ai|genai)\b", flags=re.I)

TEMPLATE_COLUMNS = [
    "study_id",
    "effect_id",
    "doi",
    "year",
    "country_iso3",
    "task_type",
    "domain",
    "nace_code",
    "model_generation",
    "expertise",
    "error_exposure",
    "time_pressure",
    "n_human",
    "mean_human",
    "sd_human",
    "n_ai",
    "mean_ai",
    "sd_ai",
    "n_collab",
    "mean_collab",
    "sd_collab",
    "coder1_include",
    "coder2_recheck_include",
    "notes",
    "source_cohort",
    "g_synergy_precomputed",
    "var_synergy_precomputed",
    "g_augmentation_precomputed",
    "var_augmentation_precomputed",
    "ai_superior_precomputed",
]

VACCARO_OSF_URL = "https://osf.io/download/uqnmx/"


def load_config(config_path: Path = DEFAULT_CONFIG) -> Dict[str, Any]:
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def infer_domain_and_nace(text: str, nace_mapping: Dict[str, str]) -> tuple[str, str]:
    lower = text.lower()
    for keyword, code in nace_mapping.items():
        if re.search(r"\b" + re.escape(keyword.lower()) + r"\b", lower):
            return keyword, str(code)
    return "unassigned", "UNASSIGNED"


def screen_openalex_candidates(
    df: pd.DataFrame,
    nace_mapping: Dict[str, str] | None = None,
) -> pd.DataFrame:
    """Exclude retracted works and score OpenAlex records for manual PRISMA screening."""
    nace_mapping = nace_mapping or {}
    if df.empty:
        return pd.DataFrame()

    work = df.copy()
    if "is_retracted" in work.columns:
        retracted_mask = work["is_retracted"].astype(str).str.strip().str.lower().isin({"true", "1", "yes"})
        work = work[~retracted_mask].copy()

    rows: List[Dict[str, Any]] = []
    for rec in work.to_dict(orient="records"):
        title = str(rec.get("title") or "")
        abstract = str(rec.get("abstract") or "")
        combined = f"{title} {abstract}".strip()
        try:
            year = int(rec.get("publication_year")) if pd.notna(rec.get("publication_year")) else 0
        except (TypeError, ValueError):
            year = 0

        is_llm_era = int(year >= 2024)
        has_3_cond = int(
            bool(HUMAN_ALONE_RE.search(combined))
            and bool(AI_ALONE_RE.search(combined))
            and bool(COLLAB_RE.search(combined))
        )
        task_type_hint = "creative" if CREATIVE_RE.search(combined) else "decision"
        error_hint = int(bool(ERROR_RE.search(combined)))
        time_hint = int(bool(TIME_RE.search(combined)))
        domain_hint, nace_hint = infer_domain_and_nace(combined, nace_mapping)
        priority_score = (has_3_cond * 2) + is_llm_era + error_hint + time_hint

        row = dict(rec)
        row.update(
            {
                "is_llm_era_2024_2026": is_llm_era,
                "has_3_conditions_hint": has_3_cond,
                "task_type_hint": task_type_hint,
                "error_exposure_hint": error_hint,
                "time_pressure_hint": time_hint,
                "domain_hint": domain_hint,
                "nace_code_hint": nace_hint,
                "priority_score": priority_score,
            }
        )
        rows.append(row)

    out = pd.DataFrame(rows)
    if not out.empty:
        sort_cols = ["priority_score"]
        ascending = [False]
        if "cited_by_count" in out.columns:
            out["cited_by_count"] = pd.to_numeric(out["cited_by_count"], errors="coerce").fillna(0)
            sort_cols.append("cited_by_count")
            ascending.append(False)
        out = out.sort_values(sort_cols, ascending=ascending).reset_index(drop=True)
    return out


def summarize_triage(screened_df: pd.DataFrame, input_total: int) -> pd.DataFrame:
    if screened_df.empty:
        return pd.DataFrame(
            [
                {
                    "input_records": input_total,
                    "retained_non_retracted": 0,
                    "llm_era_2024_2026": 0,
                    "has_3_conditions_hint": 0,
                    "task_creative_hint": 0,
                    "task_decision_hint": 0,
                    "error_exposure_hint": 0,
                    "time_pressure_hint": 0,
                    "high_priority_ge3": 0,
                }
            ]
        )
    return pd.DataFrame(
        [
            {
                "input_records": input_total,
                "retained_non_retracted": len(screened_df),
                "llm_era_2024_2026": int(screened_df["is_llm_era_2024_2026"].sum()),
                "has_3_conditions_hint": int(screened_df["has_3_conditions_hint"].sum()),
                "task_creative_hint": int((screened_df["task_type_hint"] == "creative").sum()),
                "task_decision_hint": int((screened_df["task_type_hint"] == "decision").sum()),
                "error_exposure_hint": int(screened_df["error_exposure_hint"].sum()),
                "time_pressure_hint": int(screened_df["time_pressure_hint"].sum()),
                "high_priority_ge3": int((screened_df["priority_score"] >= 3).sum()),
            }
        ]
    )


def _pick_col(cols_lower: Dict[str, str], candidates: List[str]) -> Optional[str]:
    for cand in candidates:
        if cand.lower() in cols_lower:
            return cols_lower[cand.lower()]
    return None


def convert_vaccaro_csv(
    df: pd.DataFrame,
    nace_mapping: Dict[str, str] | None = None,
) -> pd.DataFrame:
    """Convert flexible Vaccaro et al. (2024) CSV schema into coding_template.csv columns."""
    nace_mapping = nace_mapping or {}
    cols_lower = {c.strip().lower(): c for c in df.columns}

    aliases = {
        "study_id": ["paper_name", "study_id", "paper_id", "study", "paper", "id"],
        "effect_id": ["es_id", "effect_id", "experiment_id", "row_id"],
        "doi": ["doi", "url"],
        "year": ["year", "pub_year", "publication_year"],
        "country_iso3": ["country_iso3", "country", "geo"],
        "task_type": ["task_type", "type_of_task", "task"],
        "domain": ["task_desc", "domain", "task_domain", "data_type"],
        "nace_code": ["nace_code", "nace"],
        "model_generation": ["model_generation", "ai_type_cleaned", "ai_type", "model_type"],
        "expertise": ["participant_expert", "expertise", "participant_type", "expert"],
        "error_exposure": ["error_exposure", "feedback_trial_binary", "feedback_main", "feedback"],
        "time_pressure": ["time_pressure"],
        "n_human": ["n_human", "human_n", "n_h", "n_human_alone"],
        "mean_human": ["avg_perf_human_adj", "avg_perf_human", "mean_human", "human_mean", "m_h"],
        "sd_human": ["sd_perf_human", "sd_human", "human_sd", "sd_h"],
        "n_ai": ["n_ai", "ai_n", "n_a", "n_ai_alone", "n_human"],
        "mean_ai": ["avg_perf_ai_adj", "avg_perf_ai", "mean_ai", "ai_mean", "m_a"],
        "sd_ai": ["sd_perf_ai", "sd_ai", "ai_sd", "sd_a"],
        "n_collab": ["n_humanai", "n_collab", "human_ai_n", "n_hai", "n_c", "collab_n"],
        "mean_collab": ["avg_perf_humanai_adj", "avg_perf_humanai", "mean_collab", "human_ai_mean", "m_hai"],
        "sd_collab": ["sd_perf_humanai", "sd_collab", "human_ai_sd", "sd_hai"],
        "notes": ["notes", "comments"],
        "g_synergy_precomputed": ["es_s", "g_synergy"],
        "var_synergy_precomputed": ["variance_s", "var_synergy"],
        "g_augmentation_precomputed": ["es_h", "g_augmentation"],
        "var_augmentation_precomputed": ["variance_h", "var_augmentation"],
    }

    out = pd.DataFrame(index=df.index)
    for target, cand_list in aliases.items():
        matched = _pick_col(cols_lower, cand_list)
        if matched is not None:
            out[target] = df[matched]
        else:
            out[target] = ""

    if (out["study_id"].astype(str).str.strip() == "").all():
        out["study_id"] = [f"VAC_{i+1:03d}" for i in range(len(out))]
    if (out["effect_id"].astype(str).str.strip() == "").all():
        out["effect_id"] = [f"VAC_E{i+1:03d}" for i in range(len(out))]

    # Normalize task_type ("Decide" -> "decision", "Create" -> "creative")
    norm_task: List[str] = []
    for val in out["task_type"]:
        s = str(val or "").strip().lower()
        if "creat" in s:
            norm_task.append("creative")
        elif s and s != "nan":
            norm_task.append("decision")
        else:
            norm_task.append("")
    out["task_type"] = norm_task

    # Normalize expertise ("Yes" -> "expert", "No" -> "non_expert")
    norm_exp: List[str] = []
    for val in out["expertise"]:
        s = str(val or "").strip().lower()
        if s in {"yes", "1", "true", "expert", "experts"}:
            norm_exp.append("expert")
        elif s in {"no", "0", "false", "non_expert", "crowdworkers", "students"}:
            norm_exp.append("non_expert")
        else:
            norm_exp.append(s if s != "nan" else "")
    out["expertise"] = norm_exp

    # Normalize error_exposure / feedback cue
    norm_err: List[str] = []
    for val in out["error_exposure"]:
        s = str(val or "").strip().lower()
        if s in {"yes", "1", "true"}:
            norm_err.append("yes")
        elif s in {"no", "0", "false"}:
            norm_err.append("no")
        else:
            norm_err.append("")
    out["error_exposure"] = norm_err

    # Normalize model_generation (default to traditional_ml unless LLM-related)
    norm_gen: List[str] = []
    for val in out["model_generation"]:
        s = str(val or "").strip()
        if LLM_RE.search(s):
            norm_gen.append("llm")
        elif s and s.lower() != "nan":
            norm_gen.append("traditional_ml")
        else:
            norm_gen.append("traditional_ml")
    out["model_generation"] = norm_gen

    # Fill missing nace_code from domain using config mapping
    nace_vals: List[str] = []
    for ncode, dom in zip(out["nace_code"], out["domain"]):
        s = str(ncode or "").strip()
        if s and s.lower() != "nan":
            nace_vals.append(s)
        else:
            _, inferred = infer_domain_and_nace(str(dom or ""), nace_mapping)
            nace_vals.append(inferred)
    out["nace_code"] = nace_vals

    # Preserve Baseline -> ai_superior_precomputed if available
    baseline_col = _pick_col(cols_lower, ["baseline", "ai_superior"])
    if baseline_col is not None:
        out["ai_superior_precomputed"] = [
            1 if str(v).strip().lower() in {"ai", "1", "true"} else 0 for v in df[baseline_col]
        ]
    else:
        out["ai_superior_precomputed"] = ""

    out["coder1_include"] = 1
    out["coder2_recheck_include"] = ""
    out["source_cohort"] = "vaccaro_2024"
    return out[TEMPLATE_COLUMNS]


def download_vaccaro_osf_csv(dest_path: Path, url: str = VACCARO_OSF_URL, timeout: int = 60) -> Path:
    import requests

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    dest_path.write_bytes(resp.content)
    return dest_path


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Triage OpenAlex candidates and/or import Vaccaro et al. (2024) CSV data."
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--screen-openalex", type=Path, default=None, help="Path to openalex_candidates.csv")
    parser.add_argument("--download-vaccaro", action="store_true", help="Download Vaccaro/Berger combined_data.csv from OSF")
    parser.add_argument("--import-vaccaro", type=Path, default=None, help="Path to Vaccaro et al. (2024) CSV")
    parser.add_argument("--append-extension", type=Path, default=None, help="Optional 2024-2026 LLM extension CSV to append with deduplication")
    parser.add_argument("--no-extension", action="store_true", help="Disable automatic appending of protocol/llm_extension_2024_2026.csv")
    parser.add_argument("--output", type=Path, default=None, help="Optional output CSV path for --import-vaccaro")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    if args.screen_openalex is None and args.import_vaccaro is None and not args.download_vaccaro and args.append_extension is None:
        parser.error("Provide at least one of --screen-openalex, --download-vaccaro, --import-vaccaro, or --append-extension.")

    cfg = load_config(args.config)
    nace_mapping = cfg.get("nace_domain_mapping", {})

    if args.download_vaccaro:
        dl_dest = args.output_dir / "data" / "raw" / "vaccaro_2024.csv"
        download_vaccaro_osf_csv(dl_dest)
        print(f"Downloaded Vaccaro/Berger OSF CSV ({dl_dest.stat().st_size} bytes) -> {dl_dest}")
        if args.import_vaccaro is None:
            args.import_vaccaro = dl_dest

    if args.import_vaccaro is not None and args.append_extension is None and not args.no_extension:
        default_ext = REPO_ROOT / "protocol" / "llm_extension_2024_2026.csv"
        if default_ext.exists():
            args.append_extension = default_ext
            print(f"Auto-appending 2024-2026 LLM extension -> {default_ext}")

    if args.screen_openalex is not None:
        if not args.screen_openalex.exists():
            raise FileNotFoundError(f"OpenAlex candidates file not found: {args.screen_openalex}")
        raw_oa = pd.read_csv(args.screen_openalex)
        screened = screen_openalex_candidates(raw_oa, nace_mapping=nace_mapping)
        triage_summary = summarize_triage(screened, input_total=len(raw_oa))

        queue_path = args.output_dir / "data" / "processed" / "screening_queue.csv"
        triage_path = args.output_dir / "audited_outputs" / "tables" / "table_s0_screening_triage.csv"
        top50_path = args.output_dir / "audited_outputs" / "tables" / "table_s0_top50_candidates.csv"
        queue_path.parent.mkdir(parents=True, exist_ok=True)
        triage_path.parent.mkdir(parents=True, exist_ok=True)

        screened.to_csv(queue_path, index=False)
        triage_summary.to_csv(triage_path, index=False)
        top50_cols = [
            "priority_score",
            "publication_year",
            "cited_by_count",
            "is_llm_era_2024_2026",
            "has_3_conditions_hint",
            "task_type_hint",
            "error_exposure_hint",
            "time_pressure_hint",
            "nace_code_hint",
            "doi",
            "venue",
            "title",
        ]
        keep_cols = [c for c in top50_cols if c in screened.columns]
        screened[keep_cols].head(50).to_csv(top50_path, index=False)
        print(f"Screened {len(screened)} non-retracted records -> {queue_path}")
        print(f"Saved triage summary -> {triage_path}")
        print(f"Saved top-50 candidates -> {top50_path}")

    if args.import_vaccaro is not None or args.append_extension is not None:
        vac_df: pd.DataFrame | None = None
        ext_df: pd.DataFrame | None = None
        if args.import_vaccaro is not None:
            if not args.import_vaccaro.exists():
                raise FileNotFoundError(f"Vaccaro CSV file not found: {args.import_vaccaro}")
            raw_vac = pd.read_csv(args.import_vaccaro)
            vac_df = convert_vaccaro_csv(raw_vac, nace_mapping=nace_mapping)
        if args.append_extension is not None:
            if not args.append_extension.exists():
                raise FileNotFoundError(f"Extension CSV file not found: {args.append_extension}")
            raw_ext = pd.read_csv(args.append_extension)
            for col in TEMPLATE_COLUMNS:
                if col not in raw_ext.columns:
                    raw_ext[col] = ""
            ext_df = raw_ext[TEMPLATE_COLUMNS].copy()
            if "effect_id" in ext_df.columns:
                ext_df = ext_df.drop_duplicates(subset=["effect_id"], keep="last")
                if vac_df is not None and "effect_id" in vac_df.columns:
                    ext_ids = set(ext_df["effect_id"].astype(str).str.strip())
                    vac_df = vac_df[~vac_df["effect_id"].astype(str).str.strip().isin(ext_ids)]
        parts: List[pd.DataFrame] = [d for d in (vac_df, ext_df) if d is not None]
        combined = pd.concat(parts, ignore_index=True)
        out_path = args.output or (args.output_dir / "data" / "raw" / "coded_studies.csv")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        combined.to_csv(out_path, index=False)
        print(f"Saved {len(combined)} combined coded rows -> {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
