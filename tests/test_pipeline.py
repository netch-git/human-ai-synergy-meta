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
        self.assertGreaterEqual(len(code_cells), 6)
        for cell in code_cells:
            src = "".join(cell.get("source", []))
            self.assertTrue(src.strip(), f"Empty code cell: {cell.get('id')}")


if __name__ == "__main__":
    unittest.main()
