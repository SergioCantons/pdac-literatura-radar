import json
import sys
import unittest
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT / "scripts"))
from paper_watch import experimental_model, journal_impact_factor, passes_article_filter
from render_html import parse_articles

CONFIG = json.loads((PACKAGE_ROOT / "config.json").read_text(encoding="utf-8"))


def record(title, abstract, kinds=("Journal Article",)):
    return {
        "title": title,
        "abstractText": abstract,
        "pubTypeList": {"pubType": list(kinds)},
        "doi": "10.0000/example",
    }


class ArticleFilterTests(unittest.TestCase):
    def test_pdac_original_research_is_kept(self):
        paper = record(
            "Fibroblast metabolism in pancreatic ductal adenocarcinoma",
            "We investigated metabolic changes in PDAC-associated fibroblasts.",
        )
        self.assertTrue(passes_article_filter(paper, CONFIG))

    def test_pancreatic_metabolism_without_cancer_is_excluded(self):
        paper = record(
            "Mitochondrial metabolism in pancreatic beta cells",
            "We measured mitochondrial function in pancreatic beta cells.",
        )
        self.assertFalse(passes_article_filter(paper, CONFIG))

    def test_review_mislabeled_as_journal_article_is_excluded(self):
        paper = record(
            "Pancreatic cancer: an overview",
            "This review summarizes current treatment approaches for PDAC.",
        )
        self.assertFalse(passes_article_filter(paper, CONFIG))

    def test_record_without_doi_is_excluded(self):
        paper = record("PDAC fibroblast biology", "We studied PDAC-associated fibroblasts.")
        paper.pop("doi")
        self.assertFalse(passes_article_filter(paper, CONFIG))


class ExperimentalModelTests(unittest.TestCase):
    def test_patient_organoid_trial_is_labeled(self):
        paper = record("Trial", "A clinical trial tested patient-derived organoids in patients.")
        self.assertEqual(experimental_model(paper), "Pacientes/muestras humanas; organoides derivados de pacientes")

    def test_mouse_model_types_are_labeled(self):
        paper = record("PDAC", "We used syngeneic and patient-derived xenograft (PDX) orthotopic mouse models.")
        self.assertEqual(experimental_model(paper), "ratón (singénico, PDX, ortotópico)")

    def test_bioinformatics_species_is_labeled(self):
        paper = record("Analysis", "Bioinformatic analysis of a human patient cohort.")
        self.assertEqual(experimental_model(paper), "Bioinformático (humanos)")

    def test_unknown_model_is_not_inferred(self):
        paper = record("PDAC", "A study investigated PDAC pathways.")
        self.assertEqual(experimental_model(paper), "No especificado en el abstract")


class HtmlRenderTests(unittest.TestCase):
    def test_doi_with_parentheses_is_preserved(self):
        doi = "https://doi.org/10.1016/s1470-2045(26)00558-9"
        markdown = f'''# Radar

> **Ventana de publicación:** 2026-12-21 — 2026-12-27

**1 artículos seleccionados**

### 1. Trial title

**Revista:** The Lancet. Oncology · **JIF 2025:** [33.7](https://example.org/jif) · **Publicado:** 2026-12-23  
**Autores:** Example A  
**DOI:** [{doi}]({doi})  
**Temas:** PDAC · **Tipo indexado:** Journal Article

**Por qué merece atención:** Trial result.

**Abstract**

Abstract text.

---

## Criterios y límites
'''
        _, _, articles = parse_articles(markdown)
        self.assertEqual(articles[0]["doi_url"], doi)
        self.assertEqual(articles[0]["doi_label"], doi.replace("https://doi.org/", "doi:"))


class JournalMetricTests(unittest.TestCase):
    def test_verified_journal_above_threshold_is_identified(self):
        metrics = json.loads((PACKAGE_ROOT / "journal_metrics.json").read_text(encoding="utf-8"))
        paper = {"journalInfo": {"journal": {"title": "Signal transduction and targeted therapy"}}}
        self.assertEqual(journal_impact_factor(paper, metrics)["jif"], 81.2)

    def test_unknown_journal_fails_closed(self):
        metrics = json.loads((PACKAGE_ROOT / "journal_metrics.json").read_text(encoding="utf-8"))
        paper = {"journalInfo": {"journal": {"title": "Unverified Pancreatic Journal"}}}
        self.assertIsNone(journal_impact_factor(paper, metrics))


if __name__ == "__main__":
    unittest.main()
