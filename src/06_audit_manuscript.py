#!/usr/bin/env python3
"""
06_audit_manuscript.py — Strict v3 self-audit for manuscript/manuscript.qmd.

Aligned with netch-git/ai-rhetoric-vs-substance (audit_manuscript_ai_style.py):
1. Title check (no colon/em-dash/en-dash/spaced-hyphen two-part title).
2. Abstract word count bounds (from config/search_config.yaml, default 150-250).
3. Single-author voice check (no first-person plural: we/our/ours).
4. Gen-1 focal AI markers & cliché implication phrases (regex dictionaries).
5. Banned AI-cliché / hidden syntactic tell phrases.
6. Unresolved placeholders (TODO, TBD, XXX, {{...}}, example.com).
7. Optional AUDIT_FORBIDDEN_DOMAINS env var leak scan.
8. Prose diagnostics (word count, sentence length mean/SD, is/are copula rate).
"""

from __future__ import annotations

import argparse
import os
import re
import statistics
from pathlib import Path
from typing import Dict, List, Tuple

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "search_config.yaml"
DEFAULT_MANUSCRIPT = REPO_ROOT / "manuscript" / "manuscript.qmd"


def extract_qmd_title(text: str) -> str:
    fm = re.match(r"^---\n(.*?)\n---\n", text, flags=re.S)
    header = fm.group(1) if fm else text
    m = re.search(r'^title:\s*(?:"([^"]*)"|\'([^\']*)\'|(.+))$', header, flags=re.M)
    if not m:
        return ""
    return (m.group(1) or m.group(2) or m.group(3) or "").strip()


def extract_qmd_abstract(text: str) -> str:
    m = re.search(r"^abstract:\s*\|\s*\n((?:[ \t]+.*\n?)+)", text, flags=re.M)
    if not m:
        return ""
    return " ".join(line.strip() for line in m.group(1).splitlines() if line.strip())


def strip_markdown_prose(body: str) -> str:
    """Remove tables, images, code spans, math, citations, and headings for prose checks."""
    cleaned = re.sub(r"^\s*\|.*\|\s*$", " ", body, flags=re.M)
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"```.*?```", " ", cleaned, flags=re.S)
    cleaned = re.sub(r"`[^`]*`", " ", cleaned)
    cleaned = re.sub(r"\$\$.*?\$\$", " ", cleaned, flags=re.S)
    cleaned = re.sub(r"\$[^$]*\$", " ", cleaned)
    cleaned = re.sub(r"\[@[^\]]+\]", " ", cleaned)
    cleaned = re.sub(r"@[a-zA-Z0-9_:-]+", " ", cleaned)
    cleaned = re.sub(r"^#{1,6}\s+.*$", " ", cleaned, flags=re.M)
    cleaned = re.sub(r"[*_]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def audit_text(
    text: str,
    cfg: Dict,
    forbidden_domains: List[str] | None = None,
) -> Dict[str, object]:
    audit_cfg = cfg.get("manuscript_audit", {})
    min_words = int(audit_cfg.get("abstract_min_words", 150))
    max_words = int(audit_cfg.get("abstract_max_words", 250))
    single_author_voice = bool(audit_cfg.get("single_author_voice", True))
    forbid_two_part_title = bool(audit_cfg.get("forbid_two_part_title", True))
    two_part_title_pat = str(audit_cfg.get("two_part_title_pattern", r"[:\u2014\u2013]|\s-\s"))
    banned_phrases = audit_cfg.get("banned_phrases", [])
    focal_markers = audit_cfg.get("focal_ai_markers", {})
    cliche_markers = audit_cfg.get("cliche_implication_markers", {})
    placeholder_pats = audit_cfg.get("placeholder_patterns", [])

    title = extract_qmd_title(text)
    has_two_part_title = bool(title and re.search(two_part_title_pat, title))

    abstract = extract_qmd_abstract(text)
    abs_words = len(abstract.split()) if abstract else 0

    body = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S)
    prose_body = strip_markdown_prose(body)
    prose = f"{abstract}\n{prose_body}".strip()

    we_our_hits = len(re.findall(r"\b(?:we|our|ours)\b", prose, flags=re.I))

    focal_ai_hits: Dict[str, int] = {}
    for key, pat in focal_markers.items():
        matches = re.findall(pat, prose, flags=re.I)
        if matches:
            focal_ai_hits[key] = len(matches)

    cliche_implication_hits: Dict[str, int] = {}
    for key, pat in cliche_markers.items():
        matches = re.findall(pat, prose, flags=re.I)
        if matches:
            cliche_implication_hits[key] = len(matches)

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

    word_tokens = re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*", prose)
    prose_words = len(word_tokens)
    sents = [s.strip() for s in re.split(r"[.!?]+", prose) if len(s.split()) >= 4]
    sent_lens = [len(s.split()) for s in sents]
    sentence_mean_words = statistics.mean(sent_lens) if sent_lens else 0.0
    sentence_sd_words = statistics.stdev(sent_lens) if len(sent_lens) > 1 else 0.0
    copula_count = len(re.findall(r"\b(?:is|are)\b", prose, flags=re.I))
    copula_per_100w = (100.0 * copula_count / prose_words) if prose_words > 0 else 0.0

    return {
        "title": title,
        "has_two_part_title": has_two_part_title,
        "forbid_two_part_title": forbid_two_part_title,
        "single_author_voice": single_author_voice,
        "abstract_words": abs_words,
        "abstract_in_range": (min_words <= abs_words <= max_words),
        "abstract_min": min_words,
        "abstract_max": max_words,
        "we_our_hits": we_our_hits,
        "focal_ai_hits": focal_ai_hits,
        "cliche_implication_hits": cliche_implication_hits,
        "banned_hits": banned_hits,
        "placeholder_hits": placeholder_hits,
        "domain_hits": domain_hits,
        "prose_words": prose_words,
        "sentence_mean_words": round(sentence_mean_words, 1),
        "sentence_sd_words": round(sentence_sd_words, 1),
        "copula_per_100w": round(copula_per_100w, 2),
    }


def evaluate_failures(report: Dict[str, object], allow_placeholders: bool = False) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    if report.get("forbid_two_part_title", True) and report.get("has_two_part_title"):
        errors.append(f"Two-part title detected (colon/dash forbidden): {report['title']!r}")
    if not report["abstract_in_range"]:
        errors.append(
            f"Abstract word count {report['abstract_words']} out of range "
            f"[{report['abstract_min']}, {report['abstract_max']}]"
        )
    if report.get("single_author_voice", True) and int(report.get("we_our_hits", 0)) > 0:
        errors.append(
            f"First-person plural (we/our/ours) detected in single-author prose: {report['we_our_hits']}"
        )
    if report.get("focal_ai_hits"):
        errors.append(f"Gen-1 focal AI markers detected: {report['focal_ai_hits']}")
    if report.get("cliche_implication_hits"):
        errors.append(f"Cliché implication phrases detected: {report['cliche_implication_hits']}")
    if report["banned_hits"]:
        errors.append(f"Banned AI-style / hidden tell phrases detected: {report['banned_hits']}")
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
    parser = argparse.ArgumentParser(description="Strict v3 self-audit for manuscript/manuscript.qmd.")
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

    print("=== MANUSCRIPT v3 SELF-AUDIT REPORT ===")
    print(f"Title two-part (colon/dash): {report['has_two_part_title']} (target: False)")
    print(f"Abstract words: {report['abstract_words']} (target {report['abstract_min']}-{report['abstract_max']})")
    print(f"Forbidden domain hits (AUDIT_FORBIDDEN_DOMAINS): {report['domain_hits']} (target: [])")
    print(f"Placeholder hits: {report['placeholder_hits']} (target: [])")
    print(f"First-person plural (we/our/ours): {report['we_our_hits']} (target: 0)")
    print(f"Gen-1 focal AI hits: {report['focal_ai_hits']} (target: {{}})")
    print(f"Cliché implication hits: {report['cliche_implication_hits']} (target: {{}})")
    print(f"Banned / hidden AI tell hits: {report['banned_hits']} (target: {{}})")
    print(
        f"Total prose words: {report['prose_words']:,} | "
        f"Sentence length: mean={report['sentence_mean_words']:.1f}, SD={report['sentence_sd_words']:.1f} | "
        f"Copula (is/are): {report['copula_per_100w']:.2f}/100w"
    )
    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")

    if errors:
        print("Manuscript audit NEEDS REVISION.")
        return 1
    print("Manuscript audit PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
