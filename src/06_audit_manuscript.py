#!/usr/bin/env python3
"""
06_audit_manuscript.py — Strict self-audit for manuscript/manuscript.qmd.

Checks:
1. Abstract word count bounds (from config/search_config.yaml).
2. Banned AI-cliché / hyped vocabulary.
3. Unresolved placeholders (TODO, TBD, XXX, {{...}}, example.com).
4. Optional AUDIT_FORBIDDEN_DOMAINS env var leak scan.
"""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "search_config.yaml"
DEFAULT_MANUSCRIPT = REPO_ROOT / "manuscript" / "manuscript.qmd"


def extract_qmd_abstract(text: str) -> str:
    m = re.search(r"^abstract:\s*\|\s*\n((?:[ \t]+.*\n?)+)", text, flags=re.M)
    if not m:
        return ""
    return " ".join(line.strip() for line in m.group(1).splitlines() if line.strip())


def audit_text(
    text: str,
    cfg: Dict,
    forbidden_domains: List[str] | None = None,
) -> Dict[str, object]:
    audit_cfg = cfg.get("manuscript_audit", {})
    min_words = int(audit_cfg.get("abstract_min_words", 100))
    max_words = int(audit_cfg.get("abstract_max_words", 250))
    banned_phrases = audit_cfg.get("banned_phrases", [])
    placeholder_pats = audit_cfg.get("placeholder_patterns", [])

    abstract = extract_qmd_abstract(text)
    abs_words = len(abstract.split()) if abstract else 0

    # Strip YAML frontmatter for body phrase check (keep abstract included)
    body = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S)
    prose = f"{abstract}\n{body}"

    banned_hits: Dict[str, int] = {}
    for phrase in banned_phrases:
        pat = r"\b" + re.escape(phrase) + r"\b"
        matches = re.findall(pat, prose, flags=re.I)
        if matches:
            banned_hits[phrase] = len(matches)

    placeholder_hits: List[str] = []
    for pat in placeholder_pats:
        if re.search(pat, text, flags=re.I):
            placeholder_hits.append(pat)

    domain_hits: List[str] = []
    lower_text = text.lower()
    for d in forbidden_domains or []:
        if d.lower() in lower_text:
            domain_hits.append(d)

    return {
        "abstract_words": abs_words,
        "abstract_in_range": (min_words <= abs_words <= max_words),
        "abstract_min": min_words,
        "abstract_max": max_words,
        "banned_hits": banned_hits,
        "placeholder_hits": placeholder_hits,
        "domain_hits": domain_hits,
    }


def evaluate_failures(report: Dict[str, object], allow_placeholders: bool = False) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    if not report["abstract_in_range"]:
        errors.append(
            f"Abstract word count {report['abstract_words']} out of range "
            f"[{report['abstract_min']}, {report['abstract_max']}]"
        )
    if report["banned_hits"]:
        errors.append(f"Banned AI-style phrases detected: {report['banned_hits']}")
    if report["domain_hits"]:
        errors.append(f"Forbidden domains detected: {report['domain_hits']}")
    if report["placeholder_hits"]:
        msg = f"Unresolved placeholders detected: {report['placeholder_hits']}"
        if allow_placeholders:
            warnings.append(msg)
        else:
            errors.append(msg)
    return errors, warnings


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit manuscript/manuscript.qmd for style and placeholders.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--manuscript", type=Path, default=DEFAULT_MANUSCRIPT)
    parser.add_argument("--allow-placeholders", action="store_true")
    args = parser.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    text = args.manuscript.read_text(encoding="utf-8")
    raw_domains = os.environ.get("AUDIT_FORBIDDEN_DOMAINS", "").strip()
    domains = [d.strip() for d in raw_domains.split(",") if d.strip()] if raw_domains else []

    report = audit_text(text, cfg, forbidden_domains=domains)
    errors, warnings = evaluate_failures(report, allow_placeholders=args.allow_placeholders)

    print(f"Abstract words: {report['abstract_words']} (target {report['abstract_min']}-{report['abstract_max']})")
    print(f"Banned hits: {report['banned_hits']}")
    print(f"Placeholder hits: {report['placeholder_hits']}")
    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")

    if errors:
        return 1
    print("Manuscript audit PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
