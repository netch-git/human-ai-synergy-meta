"""Unit tests for the 008 human-ai-synergy-meta pipeline, audit, metadata CLI, and Colab notebook."""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_module(name: str, rel_path: str):
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD_ES = load_module("mod_03_es", "src/03_compute_effect_sizes.py")
MOD_EURO = load_module("mod_01_euro", "src/01_fetch_eurostat_oecd.py")
MOD_OA = load_module("mod_02_oa", "src/02_fetch_openalex_pilot.py")
MOD_SCREEN = load_module("mod_02b_screen", "src/02b_screen_and_seed_coding.py")
MOD_AUDIT = load_module("mod_06_audit", "src/06_audit_manuscript.py")
MOD_META = load_module("mod_apply_meta", "scripts/apply_submission_metadata.py")


class TestPipeline(unittest.TestCase):
    def test_hedges_g_and_small_sample_correction(self) -> None:
        # Equal SDs = 10, diff = 5 -> Cohen's d = 0.50; df = 38 -> J = 1 - 3/(4*38 - 1)
        g, var_g = MOD_ES.hedges_g_and_var(15.0, 10.0, 20, 10.0, 10.0, 20)
        j_expected = 1.0 - 3.0 / (4.0 * 38.0 - 1.0)
        self.assertAlmostEqual(g, 0.5 * j_expected, places=6)
        self.assertGreater(var_g, 0.0)
        var_d = (40.0 / 400.0) + (0.25 / 80.0)
        self.assertAlmostEqual(var_g, (j_expected ** 2) * var_d, places=6)

    def test_dual_baselines_synergy_flips_on_ai_superior(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "study_id": "S1",
                    "effect_id": "E1",
                    "domain": "radiology",
                    "n_human": 30,
                    "mean_human": 70.0,
                    "sd_human": 10.0,
                    "n_ai": 30,
                    "mean_ai": 85.0,  # AI > Human
                    "sd_ai": 10.0,
                    "n_collab": 30,
                    "mean_collab": 78.0,  # Better than human, worse than AI
                    "sd_collab": 10.0,
                },
                {
                    "study_id": "S2",
                    "effect_id": "E2",
                    "domain": "creative",
                    "n_human": 30,
                    "mean_human": 75.0,  # Human > AI
                    "sd_human": 10.0,
                    "n_ai": 30,
                    "mean_ai": 65.0,
                    "sd_ai": 10.0,
                    "n_collab": 30,
                    "mean_collab": 82.0,  # Better than both
                    "sd_collab": 10.0,
                },
            ]
        )
        mapping = {"radiology": "Q", "creative": "R"}
        out = MOD_ES.compute_dual_baselines(df, mapping_dict=mapping)
        # S1: AI > Human -> synergy negative, augmentation positive
        self.assertEqual(out.loc[0, "ai_superior"], 1)
        self.assertEqual(out.loc[0, "best_standalone_agent"], "AI")
        self.assertLess(out.loc[0, "g_synergy"], 0.0)
        self.assertGreater(out.loc[0, "g_augmentation"], 0.0)
        self.assertEqual(out.loc[0, "nace_code"], "Q")
        # S2: Human > AI -> synergy equals augmentation and is positive
        self.assertEqual(out.loc[1, "ai_superior"], 0)
        self.assertEqual(out.loc[1, "best_standalone_agent"], "Human")
        self.assertAlmostEqual(out.loc[1, "g_synergy"], out.loc[1, "g_augmentation"], places=6)
        self.assertGreater(out.loc[1, "g_synergy"], 0.0)
        self.assertEqual(out.loc[1, "nace_code"], "R")

    def test_cohens_kappa(self) -> None:
        self.assertAlmostEqual(MOD_ES.compute_cohens_kappa([1, 0, 1, 0], [1, 0, 1, 0]), 1.0, places=6)
        kappa_partial = MOD_ES.compute_cohens_kappa([1, 1, 0, 0, 1, 0], [1, 0, 0, 0, 1, 1])
        self.assertTrue(-1.0 <= kappa_partial <= 1.0)
        self.assertLess(kappa_partial, 1.0)

    def test_map_domain_to_nace(self) -> None:
        mapping = {"healthcare": "Q", "finance": "K", "software": "J"}
        self.assertEqual(MOD_ES.map_domain_to_nace("Healthcare Diagnostics", mapping), "Q")
        self.assertEqual(MOD_ES.map_domain_to_nace("generic trivia quiz", mapping), "UNASSIGNED")
        self.assertEqual(MOD_ES.map_domain_to_nace("", mapping), "UNASSIGNED")

    def test_eurostat_offline_fixture_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            rc = MOD_EURO.main(["--offline-fixture", "--output-dir", str(tmp_path)])
            self.assertEqual(rc, 0)
            panel = pd.read_csv(tmp_path / "data/processed/eurostat_isoc_eb_ain2_panel.csv")
            summary = pd.read_csv(tmp_path / "audited_outputs/tables/table_s1_eurostat_ai_adoption.csv")
            self.assertGreater(len(panel), 5)
            self.assertIn("ai_adoption_pct", panel.columns)
            self.assertIn("mean_ai_adoption_pct", summary.columns)

    def test_eurostat_jsonstat_parser(self) -> None:
        payload = {
            "id": ["geo", "nace_r2", "time"],
            "size": [2, 1, 2],
            "dimension": {
                "geo": {"category": {"index": {"DE": 0, "FR": 1}}},
                "nace_r2": {"category": {"index": {"J": 0}}},
                "time": {"category": {"index": {"2024": 0, "2025": 1}}},
            },
            "value": {"0": 40.0, "1": 46.5, "3": 39.2},
        }
        df = MOD_EURO.parse_jsonstat_to_df(payload)
        self.assertEqual(len(df), 3)
        self.assertEqual(set(df["country_iso3"]), {"DE", "FR"})
        self.assertAlmostEqual(float(df.loc[df["country_iso3"] == "FR", "ai_adoption_pct"].iloc[0]), 39.2)

    def test_openalex_filter_and_abstract_reconstruction(self) -> None:
        cfg = yaml.safe_load((REPO_ROOT / "config/search_config.yaml").read_text(encoding="utf-8"))
        flt = MOD_OA.build_openalex_filter(cfg)
        self.assertIn("publication_year:2015-2026", flt)
        self.assertIn("type:article|preprint", flt)
        self.assertIn("title_and_abstract.search:", flt)
        abs_text = MOD_OA.reconstruct_abstract({"Hello": [0], "world": [1], "AI": [2]})
        self.assertEqual(abs_text, "Hello world AI")

    def test_plot_figures_demo_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "src/05_plot_figures.py"), "--demo", "--output-dir", str(out_dir)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("demo=True", proc.stdout)
            for fname in [
                "fig1_synergy_vs_augmentation.png",
                "fig2_contour_funnel.png",
                "fig3_nace_ai_adoption_vs_synergy.png",
            ]:
                p = out_dir / fname
                self.assertTrue(p.is_file() and p.stat().st_size > 1000, f"Missing or tiny figure: {fname}")

    def test_manuscript_audit_detects_placeholders_and_banned_phrases(self) -> None:
        cfg = yaml.safe_load((REPO_ROOT / "config/search_config.yaml").read_text(encoding="utf-8"))
        bad_text = (
            "---\n"
            "title: Test\n"
            "abstract: |\n"
            "  This study uses TODO placeholders and moreover examines tapestry dynamics.\n"
            "---\n\n"
            "# Body\n\nFurthermore we delve into results TBD.\n"
        )
        report = MOD_AUDIT.audit_text(bad_text, cfg, forbidden_domains=["secret.corp"])
        self.assertIn("moreover", report["banned_hits"])
        self.assertIn("furthermore", report["banned_hits"])
        self.assertIn("tapestry", report["banned_hits"])
        self.assertIn("delve", report["banned_hits"])
        self.assertTrue(len(report["placeholder_hits"]) >= 2)
        errors, _ = MOD_AUDIT.evaluate_failures(report, allow_placeholders=False)
        self.assertGreaterEqual(len(errors), 3)

    def test_manuscript_audit_v3_rules_title_voice_and_lexicons(self) -> None:
        cfg = yaml.safe_load((REPO_ROOT / "config/search_config.yaml").read_text(encoding="utf-8"))
        bad_text = (
            "---\n"
            'title: "Human-AI Synergy: A Meta-Analysis"\n'
            "abstract: |\n"
            "  We conduct a meticulous analysis with crucial findings.\n"
            "---\n\n"
            "# Body\n\nMeanwhile our study bridges the gap and offers managerial implications.\n"
        )
        report = MOD_AUDIT.audit_text(bad_text, cfg)
        self.assertTrue(report["has_two_part_title"])
        self.assertEqual(report["we_our_hits"], 2)
        self.assertIn("meticulous", report["focal_ai_hits"])
        self.assertIn("crucial", report["focal_ai_hits"])
        self.assertIn("bridges_the_gap", report["cliche_implication_hits"])
        self.assertIn("managerial_implications", report["cliche_implication_hits"])
        self.assertIn("meanwhile", report["banned_hits"])
        errors, _ = MOD_AUDIT.evaluate_failures(report, allow_placeholders=False)
        self.assertGreaterEqual(len(errors), 5)

    def test_apply_submission_metadata_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            qmd = tmp_path / "manuscript.qmd"
            cff = tmp_path / "CITATION.cff"
            qmd.write_text(
                '---\ntitle: "Demo"\nauthor:\n  - name: "Author Name (Anonymized for Peer Review)"\n    affiliation: "Affiliation"\ndate: "2026"\n---\n',
                encoding="utf-8",
            )
            cff.write_text(
                'cff-version: 1.2.0\nauthors:\n  - family-names: Placeholder\n    given-names: First\n    orcid: "https://orcid.org/0000-0000-0000-0000"\n    affiliation: "None"\nrepository-code: "https://example.com"\n',
                encoding="utf-8",
            )
            MOD_META.apply_to_qmd(qmd, "Koichi Yamane", "Independent Researcher, Japan", "0009-0007-8227-5727", "me@example.org", "https://github.com/netch-git/human-ai-synergy-meta")
            MOD_META.apply_to_citation_cff(cff, "Koichi Yamane", "Independent Researcher, Japan", "0009-0007-8227-5727", "https://github.com/netch-git/human-ai-synergy-meta")
            self.assertIn("Koichi Yamane", qmd.read_text(encoding="utf-8"))
            self.assertIn("family-names: Yamane", cff.read_text(encoding="utf-8"))
            MOD_META.anonymize_qmd(qmd)
            self.assertIn("Anonymized for Peer Review", qmd.read_text(encoding="utf-8"))
            self.assertNotIn("Koichi Yamane", qmd.read_text(encoding="utf-8"))

    def test_colab_notebook_valid_json_and_cells(self) -> None:
        nb_path = REPO_ROOT / "notebooks/00_run_full_pipeline_colab.ipynb"
        self.assertTrue(nb_path.is_file())
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(nb.get("nbformat", 0), 4)
        code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
        self.assertGreaterEqual(len(code_cells), 7)
        for cell in code_cells:
            src = "".join(cell.get("source", []))
            self.assertTrue(src.strip(), f"Empty code cell: {cell.get('id')}")

    def test_eurostat_unit_filter_and_aggregate_separation(self) -> None:
        raw = pd.DataFrame(
            [
                {"country_iso3": "EU27_2020", "year": 2025, "nace_code": "J", "unit": "PC_ENT", "ai_adoption_pct": 50.0},
                {"country_iso3": "EA", "year": 2025, "nace_code": "J", "unit": "PC_ENT", "ai_adoption_pct": 52.0},
                {"country_iso3": "DE", "year": 2025, "nace_code": "J", "unit": "PC_ENT", "ai_adoption_pct": 60.0},
                {"country_iso3": "FR", "year": 2025, "nace_code": "J", "unit": "PC_ENT", "ai_adoption_pct": 40.0},
                # Different unit that must be excluded to prevent double-counting
                {"country_iso3": "DE", "year": 2025, "nace_code": "J", "unit": "PC_ENT_IUSE", "ai_adoption_pct": 99.9},
                {"country_iso3": "FR", "year": 2025, "nace_code": "J", "unit": "PC_ENT_IUSE", "ai_adoption_pct": 99.9},
            ]
        )
        summary = MOD_EURO.summarize_by_sector(raw, aggregate_geos=("EU27_2020", "EA"), target_unit="PC_ENT")
        self.assertEqual(len(summary), 1)
        row = summary.iloc[0]
        self.assertEqual(int(row["n_countries"]), 2)
        self.assertAlmostEqual(float(row["mean_ai_adoption_pct"]), 50.0)
        self.assertAlmostEqual(float(row["median_ai_adoption_pct"]), 50.0)
        self.assertAlmostEqual(float(row["eu27_ai_adoption_pct"]), 50.0)

    def test_nace_in_eurostat_scope_flag(self) -> None:
        df = pd.DataFrame(
            [
                {"study_id": "S1", "effect_id": "E1", "domain": "software", "n_human": 20, "mean_human": 70, "sd_human": 10, "n_ai": 20, "mean_ai": 75, "sd_ai": 10, "n_collab": 20, "mean_collab": 78, "sd_collab": 10},
                {"study_id": "S2", "effect_id": "E2", "domain": "healthcare", "n_human": 20, "mean_human": 70, "sd_human": 10, "n_ai": 20, "mean_ai": 75, "sd_ai": 10, "n_collab": 20, "mean_collab": 72, "sd_collab": 10},
                {"study_id": "S3", "effect_id": "E3", "domain": "finance", "n_human": 20, "mean_human": 70, "sd_human": 10, "n_ai": 20, "mean_ai": 75, "sd_ai": 10, "n_collab": 20, "mean_collab": 74, "sd_collab": 10},
                {"study_id": "S4", "effect_id": "E4", "domain": "unknown_task", "n_human": 20, "mean_human": 70, "sd_human": 10, "n_ai": 20, "mean_ai": 75, "sd_ai": 10, "n_collab": 20, "mean_collab": 73, "sd_collab": 10},
            ]
        )
        out = MOD_ES.compute_dual_baselines(df, mapping_dict={"software": "J", "healthcare": "Q", "finance": "K"})
        self.assertEqual(list(out["nace_in_eurostat_scope"]), [True, False, False, False])

    def test_screen_openalex_candidates_and_triage(self) -> None:
        raw = pd.DataFrame(
            [
                {
                    "title": "Human-AI collaboration in clinical diagnosis under time pressure",
                    "abstract": "We compare human-only, AI-only, and human-AI conditions when AI makes errors.",
                    "publication_year": 2025,
                    "cited_by_count": 12,
                    "is_retracted": False,
                },
                {
                    "title": "Retracted study on creative writing",
                    "abstract": "Human-alone vs AI-alone.",
                    "publication_year": 2025,
                    "cited_by_count": 100,
                    "is_retracted": True,
                },
            ]
        )
        screened = MOD_SCREEN.screen_openalex_candidates(raw, nace_mapping={"clinical": "Q"})
        self.assertEqual(len(screened), 1)
        row = screened.iloc[0]
        self.assertEqual(row["is_llm_era_2024_2026"], 1)
        self.assertEqual(row["has_3_conditions_hint"], 1)
        self.assertEqual(row["error_exposure_hint"], 1)
        self.assertEqual(row["time_pressure_hint"], 1)
        self.assertEqual(row["priority_score"], 5)
        self.assertEqual(row["nace_code_hint"], "Q")
        triage = MOD_SCREEN.summarize_triage(screened, input_total=len(raw))
        self.assertEqual(int(triage.iloc[0]["high_priority_ge3"]), 1)

    def test_convert_vaccaro_csv_schema(self) -> None:
        raw_vac = pd.DataFrame(
            [
                {
                    "paper_id": "P10",
                    "experiment_id": "EXP1",
                    "pub_year": 2022,
                    "task_type": "decision",
                    "task_domain": "software debugging",
                    "ai_type": "Deep Learning",
                    "human_n": 40,
                    "human_mean": 0.65,
                    "human_sd": 0.15,
                    "ai_n": 40,
                    "ai_mean": 0.72,
                    "ai_sd": 0.12,
                    "human_ai_n": 40,
                    "human_ai_mean": 0.69,
                    "human_ai_sd": 0.14,
                }
            ]
        )
        converted = MOD_SCREEN.convert_vaccaro_csv(raw_vac, nace_mapping={"software": "J"})
        self.assertEqual(len(converted), 1)
        self.assertEqual(converted.loc[0, "study_id"], "P10")
        self.assertEqual(converted.loc[0, "nace_code"], "J")
        self.assertEqual(converted.loc[0, "model_generation"], "traditional_ml")
        self.assertEqual(converted.loc[0, "source_cohort"], "vaccaro_2024")
        for col in ["n_human", "mean_human", "sd_human", "n_ai", "mean_ai", "sd_ai", "n_collab", "mean_collab", "sd_collab"]:
            self.assertIn(col, converted.columns)

    def test_screen_broadened_cues_and_top50_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            oa_csv = tmp_path / "openalex_candidates.csv"
            pd.DataFrame(
                [
                    {
                        "title": "Human-AI teaming and automation bias with GPT-4",
                        "abstract": "We compared humans alone, GPT-4 alone, and AI-assisted teams on incorrect predictions.",
                        "publication_year": 2025,
                        "cited_by_count": 30,
                        "is_retracted": False,
                        "doi": "https://doi.org/10.0000/example",
                        "venue": "Test Venue",
                    }
                ]
            ).to_csv(oa_csv, index=False)
            rc = MOD_SCREEN.main(["--screen-openalex", str(oa_csv), "--output-dir", str(tmp_path)])
            self.assertEqual(rc, 0)
            top50 = pd.read_csv(tmp_path / "audited_outputs/tables/table_s0_top50_candidates.csv")
            self.assertEqual(len(top50), 1)
            self.assertEqual(int(top50.loc[0, "has_3_conditions_hint"]), 1)
            self.assertEqual(int(top50.loc[0, "error_exposure_hint"]), 1)
            self.assertNotIn("abstract", top50.columns)

    def test_precomputed_osf_effect_sizes_passthrough(self) -> None:
        raw = pd.DataFrame(
            [
                {
                    "Paper_Name": "Lai_2020",
                    "ES_ID": "1.1.1.1",
                    "Year": 2020,
                    "Task_Type": "Decide",
                    "Task_Desc": "Detect deceptive hotel reviews",
                    "AI_Type_Cleaned": "Shallow",
                    "Participant_Expert": "No",
                    "feedback_trial_binary": "yes",
                    "N_Human": 80,
                    "Avg_Perf_Human_Adj": 0.546,
                    "Sd_Perf_Human": 0.3043,
                    "Avg_Perf_AI_Adj": 0.863,
                    "Sd_Perf_AI": 0.0,
                    "N_HumanAI": 80,
                    "Avg_Perf_HumanAI_Adj": 0.604,
                    "Sd_Perf_HumanAI": 0.305,
                    "Baseline": "AI",
                    "es_s": -1.194163,
                    "variance_s": 0.029456,
                    "es_h": 0.189394,
                    "variance_h": 0.025112,
                }
            ]
        )
        converted = MOD_SCREEN.convert_vaccaro_csv(raw, nace_mapping={"hotel": "I"})
        self.assertEqual(converted.loc[0, "task_type"], "decision")
        self.assertEqual(converted.loc[0, "expertise"], "non_expert")
        self.assertEqual(converted.loc[0, "error_exposure"], "yes")
        out = MOD_ES.compute_dual_baselines(converted, mapping_dict={"hotel": "I"})
        self.assertAlmostEqual(float(out.loc[0, "g_synergy"]), -1.194163, places=5)
        self.assertAlmostEqual(float(out.loc[0, "g_augmentation"]), 0.189394, places=5)
        self.assertEqual(int(out.loc[0, "ai_superior"]), 1)

    def test_merge_eurostat_handles_nan_country_iso3(self) -> None:
        studies = pd.DataFrame(
            [
                {"study_id": "S1", "country_iso3": float("nan"), "year": 2024, "nace_code": "J", "g_synergy": 0.1}
            ]
        )
        euro = pd.DataFrame(
            [
                {"country_iso3": "DE", "year": 2024, "nace_code": "J", "unit": "PC_ENT", "ai_adoption_pct": 45.0},
                {"country_iso3": "FR", "year": 2024, "nace_code": "J", "unit": "PC_ENT", "ai_adoption_pct": 35.0},
            ]
        )
        merged = MOD_ES.merge_eurostat_panel(studies, euro)
        self.assertEqual(len(merged), 1)
        self.assertAlmostEqual(float(merged.loc[0, "ai_adoption_pct"]), 40.0)

    def test_append_extension_combines_cohorts(self) -> None:
        ext_path = REPO_ROOT / "protocol/llm_extension_2024_2026.csv"
        self.assertTrue(ext_path.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            vac_csv = tp / "vac.csv"
            pd.DataFrame(
                [
                    {
                        "Paper_Name": "Lai_2020",
                        "ES_ID": "VAC_E1",
                        "Year": 2020,
                        "Task_Type": "Decide",
                        "Task_Desc": "Detect deceptive hotel reviews",
                        "N_Human": 80,
                        "Avg_Perf_Human_Adj": 0.55,
                        "Sd_Perf_Human": 0.30,
                        "Avg_Perf_AI_Adj": 0.86,
                        "Sd_Perf_AI": 0.0,
                        "N_HumanAI": 80,
                        "Avg_Perf_HumanAI_Adj": 0.60,
                        "Sd_Perf_HumanAI": 0.30,
                        "Baseline": "AI",
                        "es_s": -1.1,
                        "variance_s": 0.03,
                        "es_h": 0.2,
                        "variance_h": 0.025,
                    }
                ]
            ).to_csv(vac_csv, index=False)
            out_csv = tp / "coded_studies.csv"
            rc = MOD_SCREEN.main(
                ["--import-vaccaro", str(vac_csv), "--append-extension", str(ext_path), "--output", str(out_csv)]
            )
            self.assertEqual(rc, 0)
            ext_n = len(pd.read_csv(ext_path))
            self.assertGreaterEqual(ext_n, 22)
            combined = pd.read_csv(out_csv)
            self.assertEqual(len(combined), 1 + ext_n)
            self.assertEqual(set(combined["model_generation"]), {"traditional_ml", "llm"})
            self.assertEqual(int((combined["source_cohort"] == "llm_extension_2024_2026").sum()), ext_n)


if __name__ == "__main__":
    unittest.main()
