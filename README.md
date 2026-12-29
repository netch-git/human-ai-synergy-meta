# human-ai-synergy-meta

**When Does Human–AI Collaboration Yield Synergy Versus Loss? A Multilevel Meta-Analysis Separating Task Type, Error Exposure, and Expertise, Integrated with European Enterprise AI Adoption Data**

人間とAIの協働はいつ「シナジー」から「過信・嫌悪の損失」へ転じるのか？―意思決定・創作・誤り露出を分離した多層メタ分析と欧州企業AI導入パネルの統合検証

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/netch-git/human-ai-synergy-meta/blob/main/notebooks/00_run_full_pipeline_colab.ipynb)
[![DOI](https://zenodo.org/badge/github/1511251873.svg)](https://doi.org/10.5281/zenodo.25754062)

* **Origin Archive**: [`netch-git/paper-idea-archive`](https://github.com/netch-git/paper-idea-archive) (`008`)
* **Base Constitution**: [`netch-git/paper-template`](https://github.com/netch-git/paper-template)
* **Role Model**: [`netch-git/ai-rhetoric-vs-substance`](https://github.com/netch-git/ai-rhetoric-vs-substance) (`000`)

---

## Overview

This repository provides a reproducible, end-to-end submission pipeline combining:
1. **Dual-Baseline Three-Level Meta-Analysis** (`metafor` + `clubSandwich` CR2 RVE): Following Vaccaro et al. (2024), separately estimates (a) **Synergy** (`Human+AI` vs. `max(Human, AI)`) and (b) **Augmentation** (`Human+AI` vs. `Human-only`) using small-sample corrected Hedges' *g*, incorporating 2024–2026 LLM experiments and testing moderators (`task_type`, `model_generation`, `expertise`, `error_exposure`, `time_pressure`, `ai_superior`).
2. **Cross-Level European Enterprise AI Adoption Integration**: Maps experimental task domains to **NACE Rev. 2** sectors and integrates **Eurostat `isoc_eb_ain2`** (2021–2025 enterprise AI adoption by activity) alongside **OECD.AI Policy Observatory** context indicators.

## Target Journals (Subscription Hybrid / Zero-APC Track)

1. **Organizational Behavior and Human Decision Processes** (Elsevier / Hybrid OA, $0 subscription track)
2. **Computers in Human Behavior / International Journal of Human-Computer Studies** (Elsevier / Hybrid OA, $0 subscription track)
3. **Information Systems Research / MIS Quarterly** (INFORMS / UMN, Hybrid OA, $0 subscription track)

## Open Data Sources

* **Eurostat (`isoc_eb_ain2`)**: [Eurostat Data Browser – isoc_eb_ain2](https://ec.europa.eu/eurostat/databrowser/view/isoc_eb_ain2/) (`https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/isoc_eb_ain2`)
* **OECD.AI Policy Observatory**: [https://oecd.ai/en/](https://oecd.ai/en/)
* **OpenAlex API / Semantic Scholar / PubMed / Crossref / arXiv / PsyArXiv / J-STAGE** (zero-cost bibliographic retrieval)

## Repository Structure

```text
human-ai-synergy-meta/
├── GEMINI.md                               # Research & reproducibility constitution
├── CITATION.cff                            # Software & citation metadata
├── requirements.txt                        # Python dependencies
├── config/
│   └── search_config.yaml                  # Externalized API, PRISMA, NACE mapping & R config
├── protocol/
│   ├── proposal.md                         # Full Japanese research proposal & OSF draft
│   └── coding_template.csv                 # Vaccaro et al. (2024)+ coding schema template
├── src/
│   ├── 01_fetch_eurostat_oecd.py           # Step 1: Fetch Eurostat isoc_eb_ain2 (strict unit=PC_ENT)
│   ├── 02_fetch_openalex_pilot.py          # Step 2: OpenAlex structured filter/select retrieval
│   ├── 02b_screen_and_seed_coding.py       # Step 2b: PRISMA triage & Vaccaro (2024) CSV importer
│   ├── 03_compute_effect_sizes.py          # Step 3: Hedges' g, dual baselines, kappa & NACE merge
│   ├── 04_meta_analysis.R                  # Step 4: 3-level REML + CR2 RVE + scope/bias tests (R)
│   ├── 05_plot_figures.py                  # Step 5: 300 DPI publication figures (Figs. 1–3)
│   └── 06_audit_manuscript.py              # Step 6: Strict self-audit (AI tells, placeholders)
├── scripts/
│   └── apply_submission_metadata.py        # Double-blind anonymize / apply author metadata CLI
├── notebooks/
│   └── 00_run_full_pipeline_colab.ipynb    # End-to-end Google Colab CPU replication notebook
├── audited_outputs/
│   ├── figures/                            # Publication-ready 300 DPI PNGs
│   └── tables/                             # Audited CSV summary tables
├── manuscript/
│   ├── _quarto.yml
│   ├── manuscript.qmd                      # Single-source manuscript (docx / pdf / tex)
│   └── references.bib                      # Primary-source verified BibTeX entries
└── tests/
    ├── test_smoke.py                       # Template layout & compliance smoke tests
    └── test_pipeline.py                    # Unit tests for effect sizes, audit, CLI & Colab
```

## Eurostat Data Scope Note

- `src/01_fetch_eurostat_oecd.py` strictly filters `unit=PC_ENT` (percentage of enterprises) to avoid double-counting across Eurostat measurement units, and reports `EU27_2020` separately (`eu27_ai_adoption_pct`) from individual-country means/medians (`n_countries`).
- Eurostat `isoc_eb_ain2` (`C10-S951_X_K`) covers NACE Rev. 2 sections `C, D, E, F, G, H, I, J, L, M, N` and excludes `K` (finance), `Q` (healthcare), and `R` (creative/arts). `src/03_compute_effect_sizes.py` adds `nace_in_eurostat_scope`, and `src/04_meta_analysis.R` runs an explicit `Synergy_Eurostat_InScope_Only` sensitivity check.

## Quick Start (Local CLI)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Step 1: Fetch Eurostat isoc_eb_ain2 panel (strict unit=PC_ENT; or --offline-fixture)
python3 src/01_fetch_eurostat_oecd.py --mode pilot

# Step 2: Retrieve OpenAlex candidates (set OPENALEX_API_KEY in environment)
export OPENALEX_API_KEY="your_key_here"
python3 src/02_fetch_openalex_pilot.py --mode pilot

# Step 2b: Triage OpenAlex candidates (and optionally import Vaccaro et al. 2024 CSV)
python3 src/02b_screen_and_seed_coding.py --screen-openalex data/processed/openalex_candidates.csv
# python3 src/02b_screen_and_seed_coding.py --import-vaccaro data/raw/vaccaro_2024.csv

# Step 3: Compute dual-baseline Hedges' g, Cohen's kappa & merge NACE panel
python3 src/03_compute_effect_sizes.py --input data/raw/coded_studies.csv

# Step 4: Run 3-level meta-analysis & Egger test in R (requires metafor, clubSandwich)
Rscript src/04_meta_analysis.R

# Step 5: Render 300 DPI figures (use --demo before full coding is complete)
python3 src/05_plot_figures.py --demo

# Step 6: Self-audit manuscript & run full unit test suite
python3 src/06_audit_manuscript.py --allow-placeholders
python3 -m unittest discover -s tests -v
```

### Double-Blind Peer Review Metadata Switching

```bash
# Anonymize for double-blind submission
python3 scripts/apply_submission_metadata.py --mode anonymize

# Restore author metadata for camera-ready / preprint
python3 scripts/apply_submission_metadata.py --mode apply \
  --name "Koichi Yamane" \
  --affiliation "Independent Researcher, Japan" \
  --orcid "0009-0007-8227-5727" \
  --email "your-personal-email@domain.org" \
  --repo-url "https://github.com/netch-git/human-ai-synergy-meta"
```

## Google Colab Execution

Open [`notebooks/00_run_full_pipeline_colab.ipynb`](notebooks/00_run_full_pipeline_colab.ipynb) in Google Colab (CPU runtime). The notebook resolves a clean portable workspace, installs Python and R dependencies (`metafor`, `clubSandwich`, `jsonlite`), executes Steps 01–06 sequentially, renders inline figure previews, runs the unit test suite and manuscript audit, and downloads `human_ai_synergy_audited_outputs.zip`.
