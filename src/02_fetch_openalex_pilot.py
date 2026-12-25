#!/usr/bin/env python3
"""
02_fetch_openalex_pilot.py — Structured OpenAlex API retrieval (PRISMA 2020 identification).

Follows GEMINI.md rules:
- Uses https://api.openalex.org/works with filter= and minimal select=.
- Reads optional OPENALEX_API_KEY from environment (never hardcoded).
- Supports --mode pilot (default, 20 works), --mode full, and --dry-run.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "search_config.yaml"


def load_config(config_path: Path = DEFAULT_CONFIG) -> Dict[str, Any]:
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def build_openalex_filter(cfg: Dict[str, Any]) -> str:
    lit = cfg["literature_search"]
    yr_min = int(lit["publication_year_min"])
    yr_max = int(lit["publication_year_max"])
    work_types = lit.get("openalex_work_types", ["article", "preprint"])
    type_expr = "|".join(str(t).strip() for t in work_types if str(t).strip())
    inter_group = " OR ".join(f'"{t}"' for t in lit["query_terms"]["intervention"])
    phenom_group = " OR ".join(f'"{t}"' for t in lit["query_terms"]["outcome_phenomenon"])
    design_group = " OR ".join(f'"{t}"' for t in lit["query_terms"]["design"])
    query_expr = f"({inter_group}) AND ({phenom_group}) AND ({design_group})"
    parts = [f"publication_year:{yr_min}-{yr_max}"]
    if type_expr:
        parts.append(f"type:{type_expr}")
    parts.append(f"title_and_abstract.search:{query_expr}")
    return ",".join(parts)


def reconstruct_abstract(inv_index: Dict[str, List[int]] | None) -> str:
    if not inv_index:
        return ""
    max_pos = max(pos for positions in inv_index.values() for pos in positions)
    words = [""] * (max_pos + 1)
    for token, positions in inv_index.items():
        for pos in positions:
            words[pos] = token
    return " ".join(w for w in words if w).strip()


def normalize_work(work: Dict[str, Any]) -> Dict[str, Any]:
    primary_loc = work.get("primary_location") or {}
    source = primary_loc.get("source") or {}
    authors = [
        (a.get("author") or {}).get("display_name", "")
        for a in (work.get("authorships") or [])[:5]
    ]
    return {
        "openalex_id": work.get("id", ""),
        "doi": work.get("doi", ""),
        "title": work.get("title", ""),
        "publication_year": work.get("publication_year"),
        "venue": source.get("display_name", ""),
        "cited_by_count": work.get("cited_by_count", 0),
        "is_retracted": bool(work.get("is_retracted", False)),
        "first_authors": "; ".join(a for a in authors if a),
        "abstract": reconstruct_abstract(work.get("abstract_inverted_index")),
    }


def fetch_openalex(cfg: Dict[str, Any], mode: str = "pilot", timeout: int = 30) -> tuple[pd.DataFrame, int]:
    lit = cfg["literature_search"]
    endpoint = lit["openalex_endpoint"]
    select_fields = ",".join(lit["openalex_select"])
    filter_expr = build_openalex_filter(cfg)
    max_records = int(lit["pilot_limit"] if mode == "pilot" else lit["full_max_records"])
    per_page = min(100, max_records)
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()

    rows: List[Dict[str, Any]] = []
    total_available = 0
    cursor = "*"

    sort_expr = str(lit.get("openalex_sort", "cited_by_count:desc") or "").strip()

    while len(rows) < max_records:
        params: Dict[str, Any] = {
            "filter": filter_expr,
            "select": select_fields,
            "per-page": per_page,
            "cursor": cursor,
        }
        if sort_expr:
            params["sort"] = sort_expr
        if api_key:
            params["api_key"] = api_key
        resp = requests.get(endpoint, params=params, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
        meta = payload.get("meta") or {}
        if total_available == 0:
            total_available = int(meta.get("count", 0))
        results = payload.get("results") or []
        if not results:
            break
        for w in results:
            rows.append(normalize_work(w))
            if len(rows) >= max_records:
                break
        next_cursor = meta.get("next_cursor")
        if not next_cursor:
            break
        cursor = next_cursor

    return pd.DataFrame(rows), total_available


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch candidate studies from OpenAlex API.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--mode", choices=["pilot", "full"], default="pilot")
    parser.add_argument("--dry-run", action="store_true", help="Print filter query without network call.")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    filter_expr = build_openalex_filter(cfg)
    if args.dry_run:
        print(f"DRY RUN endpoint={cfg['literature_search']['openalex_endpoint']}")
        print(f"DRY RUN filter={filter_expr}")
        print(f"DRY RUN select={','.join(cfg['literature_search']['openalex_select'])}")
        return 0

    df, total_available = fetch_openalex(cfg, mode=args.mode)
    n_retracted = int(df["is_retracted"].sum()) if not df.empty else 0

    cand_path = args.output_dir / "data" / "processed" / "openalex_candidates.csv"
    prisma_path = args.output_dir / "audited_outputs" / "tables" / "prisma_identification_counts.csv"
    cand_path.parent.mkdir(parents=True, exist_ok=True)
    prisma_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(cand_path, index=False)
    prisma_df = pd.DataFrame(
        [
            {
                "database": "OpenAlex",
                "mode": args.mode,
                "total_hits": total_available,
                "retrieved_records": len(df),
                "retracted_flagged": n_retracted,
                "non_retracted_retained": len(df) - n_retracted,
            }
        ]
    )
    prisma_df.to_csv(prisma_path, index=False)
    print(f"Retrieved {len(df)} / {total_available} records (retracted={n_retracted}) -> {cand_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
