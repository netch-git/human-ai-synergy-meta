#!/usr/bin/env python3
"""
scripts/apply_submission_metadata.py — Stdlib-only double-blind anonymizer & metadata injector.

Modes:
  --mode anonymize : Replaces author identity in manuscript/manuscript.qmd with anonymous placeholders.
  --mode apply     : Injects author name, affiliation, ORCID, email, and repository URL into
                     manuscript/manuscript.qmd and CITATION.cff.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[1]


def split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split()
    if len(parts) >= 2:
        return " ".join(parts[:-1]), parts[-1]
    return full_name.strip(), ""


def normalize_orcid(orcid: str) -> str:
    o = orcid.strip()
    if not o:
        return ""
    return o if o.startswith("http") else f"https://orcid.org/{o}"


def update_qmd_author_block(text: str, new_block: str) -> str:
    pattern = re.compile(r"^author:\s*\n(?:[ \t]+.*\n)+", flags=re.M)
    if pattern.search(text):
        return pattern.sub(new_block, text, count=1)
    return re.sub(r"^(subtitle:.*\n)", r"\1" + new_block, text, count=1, flags=re.M)


def anonymize_qmd(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    anon_block = (
        "author:\n"
        '  - name: "Author Name (Anonymized for Peer Review)"\n'
        '    affiliation: "Affiliation"\n'
    )
    updated = update_qmd_author_block(text, anon_block)
    path.write_text(updated, encoding="utf-8")


def apply_to_qmd(path: Path, name: str, affiliation: str, orcid: str, email: str, repo_url: str) -> None:
    text = path.read_text(encoding="utf-8")
    orcid_url = normalize_orcid(orcid)
    lines = [
        "author:",
        f'  - name: "{name}"',
        f'    affiliation: "{affiliation}"',
    ]
    if orcid_url:
        lines.append(f'    orcid: "{orcid_url}"')
    if email:
        lines.append(f'    email: "{email}"')
    block = "\n".join(lines) + "\n"
    updated = update_qmd_author_block(text, block)
    if repo_url:
        updated = updated.replace("{{REPO_URL}}", repo_url)
    path.write_text(updated, encoding="utf-8")


def apply_to_citation_cff(path: Path, name: str, affiliation: str, orcid: str, repo_url: str) -> None:
    if not path.exists():
        return
    given, family = split_name(name)
    orcid_url = normalize_orcid(orcid)
    lines = path.read_text(encoding="utf-8").splitlines()
    out: List[str] = []
    for line in lines:
        if line.strip().startswith("- family-names:") and family:
            out.append(f'  - family-names: {family}')
        elif line.strip().startswith("given-names:") and given:
            out.append(f'    given-names: {given}')
        elif line.strip().startswith("orcid:") and orcid_url:
            out.append(f'    orcid: "{orcid_url}"')
        elif line.strip().startswith("affiliation:") and affiliation:
            out.append(f'    affiliation: "{affiliation}"')
        elif line.strip().startswith("repository-code:") and repo_url:
            out.append(f'repository-code: "{repo_url}"')
        else:
            out.append(line)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Switch between anonymized and camera-ready submission metadata.")
    parser.add_argument("--mode", choices=["anonymize", "apply"], required=True)
    parser.add_argument("--qmd", type=Path, default=REPO_ROOT / "manuscript" / "manuscript.qmd")
    parser.add_argument("--cff", type=Path, default=REPO_ROOT / "CITATION.cff")
    parser.add_argument("--name", default="Koichi Yamane")
    parser.add_argument("--affiliation", default="Independent Researcher, Japan")
    parser.add_argument("--orcid", default="0009-0007-8227-5727")
    parser.add_argument("--email", default="")
    parser.add_argument("--repo-url", default="https://github.com/netch-git/human-ai-synergy-meta")
    args = parser.parse_args(argv)

    if args.mode == "anonymize":
        anonymize_qmd(args.qmd)
        print(f"Anonymized author block -> {args.qmd}")
    else:
        apply_to_qmd(args.qmd, args.name, args.affiliation, args.orcid, args.email, args.repo_url)
        apply_to_citation_cff(args.cff, args.name, args.affiliation, args.orcid, args.repo_url)
        print(f"Applied author metadata -> {args.qmd}, {args.cff}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
