#!/usr/bin/env python3
"""Create a weekly, DOI-linked original-research digest from Europe PMC."""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
USER_AGENT = "pancreas-paper-watch/0.1 (weekly biomedical literature digest)"


def fetch(query: str, page_size: int) -> list[dict]:
    params = {"query": query, "format": "json", "resultType": "core", "pageSize": page_size}
    req = Request(f"{API}?{urlencode(params)}", headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=40) as response:
                payload = json.load(response)
            return payload.get("resultList", {}).get("result", [])
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            if attempt == 2:
                raise RuntimeError(f"Europe PMC no respondió tras 3 intentos: {exc}") from exc
            time.sleep(2 ** attempt)
    return []


def flat_text(record: dict) -> str:
    return f"{record.get('title', '')} {record.get('abstractText', '')}".lower()


def publication_types(record: dict) -> list[str]:
    values = record.get("pubTypeList", {}).get("pubType", [])
    if isinstance(values, str):
        values = [values]
    return [str(value).strip() for value in values if value]


def passes_article_filter(record: dict, config: dict) -> bool:
    types = {kind.lower() for kind in publication_types(record)}
    title = str(record.get("title", "")).lower()
    if not types or types.intersection(config["excluded_publication_types"]):
        return False
    if not types.intersection({"journal article", "research article", "research-article", "clinical trial", "clinical study", "randomized controlled trial"}):
        return False
    if any(phrase in title for phrase in config["excluded_title_phrases"]):
        return False
    # Keep papers whose title is pancreatic-cancer-specific. Allow KRAS mechanism papers
    # only when the abstract explicitly places the work in pancreatic cancer/PDAC.
    text = flat_text(record)
    abstract = str(record.get("abstractText", "")).lower()
    anchors = config["pancreatic_cancer_anchors"]
    title_is_specific = any(anchor in title for anchor in anchors)
    kras_paper_in_scope = "kras" in title and any(anchor in abstract for anchor in anchors)
    if not (title_is_specific or kras_paper_in_scope):
        return False
    # Europe PMC sometimes calls reviews generic Journal Articles; inspect their abstract too.
    if any(phrase in text for phrase in config["review_abstract_phrases"]):
        return False
    if str(record.get("isReview", "")).lower() == "true":
        return False
    return bool(record.get("doi") and record.get("abstractText"))


def matching_topics(record: dict, topics: dict) -> list[str]:
    text = flat_text(record)
    matched = []
    for name, definition in topics.items():
        if any(term.lower() in text for term in definition["match_terms"]):
            matched.append(name)
    return matched


def experimental_model(record: dict) -> str:
    """Return a conservative, abstract-grounded experimental model label."""
    text = flat_text(record)
    models = []
    is_bioinformatics = any(term in text for term in (
        "bioinformatic", "in silico", "transcriptomic analysis", "genomic analysis",
        "gene expression dataset", "single-cell rna sequencing", "single cell rna sequencing",
    ))
    human = any(term in text for term in (
        "patients", "human samples", "human tissue", "clinical trial",
        "clinical study", "patient cohort", "human cohort",
    ))
    mouse = any(term in text for term in (
        "mouse", "mice", "murine", "syngeneic", "xenograft", "orthotopic",
        "genetically engineered mouse", "gemm",
    ))
    if is_bioinformatics:
        human_data = any(term in text for term in ("human dataset", "human cohort", "human samples", "patient cohort", "patient samples", "patients' data"))
        mouse_data = any(term in text for term in ("mouse dataset", "mouse cohort", "mouse samples", "murine dataset", "murine samples", "mouse tissue", "murine tissue"))
        species = "humanos" if human_data and not mouse_data else "ratón" if mouse_data and not human_data else "humanos y ratón" if human_data and mouse_data else "especie no especificada en abstract"
        models.append(f"Bioinformático ({species})")
    if human and (not is_bioinformatics or "patient-derived" in text or "clinical trial" in text or "clinical study" in text):
        models.append("Pacientes/muestras humanas")
    if "organoid" in text:
        models.append("organoides derivados de pacientes" if "patient-derived organoid" in text else "organoides (origen no especificado)")
    if any(term in text for term in ("cell line", "cell lines", "pdac cells", "cancer cells", "tumour cells", "tumor cells")):
        models.append("células tumorales/cultivos celulares")
    if mouse:
        mouse_types = []
        if "syngeneic" in text:
            mouse_types.append("singénico")
        if "patient-derived xenograft" in text or "pdx" in text:
            mouse_types.append("PDX")
        elif "xenograft" in text:
            mouse_types.append("xenoinjerto")
        if "orthotopic" in text:
            mouse_types.append("ortotópico")
        if "genetically engineered mouse" in text or "gemm" in text:
            mouse_types.append("genéticamente modificado")
        models.append("ratón" + (f" ({', '.join(dict.fromkeys(mouse_types))})" if mouse_types else " (tipo no especificado)"))
    return "; ".join(dict.fromkeys(models)) if models else "No especificado en el abstract"


def md_escape(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def journal_impact_factor(record: dict, metrics: dict) -> dict | None:
    title = record.get("journalInfo", {}).get("journal", {}).get("title", "")
    normalized = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    for journal in metrics["journals"]:
        aliases = [re.sub(r"[^a-z0-9]+", " ", alias.lower()).strip() for alias in journal["aliases"]]
        if normalized in aliases:
            return journal
    return None


def create_report(start: date, end: date, out: Path, page_size: int, config_path: Path | None = None, metrics_path: Path | None = None) -> tuple[int, int]:
    config = json.loads((config_path or ROOT / "config.json").read_text(encoding="utf-8"))
    metrics = json.loads((metrics_path or ROOT / "journal_metrics.json").read_text(encoding="utf-8"))
    date_clause = f"FIRST_PDATE:[{start.isoformat()} TO {end.isoformat()}]"
    found: dict[str, dict] = {}
    raw_count = 0
    for name, topic in config["topics"].items():
        records = fetch(f"{date_clause} AND {topic['query']}", page_size)
        raw_count += len(records)
        for record in records:
            key = (record.get("pmid") or record.get("doi") or record.get("id") or "").lower()
            if not key:
                continue
            if key not in found:
                found[key] = record
    selected = []
    research_candidates = 0
    for record in found.values():
        topics = matching_topics(record, config["topics"])
        if topics and passes_article_filter(record, config):
            research_candidates += 1
            metric = journal_impact_factor(record, metrics)
            if not metric or metric["jif"] < metrics["minimum_jif"]:
                continue
            record["_matched_topics"] = topics
            record["_journal_metric"] = metric
            selected.append(record)
    selected.sort(key=lambda r: (r.get("firstPublicationDate", ""), r.get("title", "").lower()), reverse=True)

    lines = [
        "# Radar semanal de investigación | Páncreas y PDAC",
        "",
        f"> **Ventana de publicación:** {start.isoformat()} — {end.isoformat()}  ",
        "> **Tipo de contenido:** artículos de investigación originales; se excluyen reviews, editoriales, opiniones, cartas y registros sin DOI o abstract.",
        f"> **Impact factor:** JIF ≥ {metrics['minimum_jif']:.0f}, último ciclo JCR disponible: {metrics['jcr_release']} (datos {metrics['jif_year']}); solo revistas con métrica verificada en `journal_metrics.json`.",
        "> **Fuente:** [Europe PMC](https://europepmc.org/), agregador biomédico que indexa PubMed y otras fuentes; se usa el título de revista para aplicar el filtro JIF.",
        "",
        f"**{len(selected)} artículos seleccionados** · {research_candidates} candidatos de investigación tras los filtros temáticos/editoriales · {len(found)} registros únicos recuperados · {raw_count} resultados antes de deduplicar.",
        "",
        "## Selección de esta semana",
        "",
    ]
    if not selected:
        lines += ["No se encontraron artículos que cumplan todos los criterios en esta ventana.", "", "*La indexación puede retrasarse respecto a la fecha de publicación; conviene revisar también semanas anteriores en futuras ejecuciones.*", ""]
    for index, record in enumerate(selected, start=1):
        raw_title = html.unescape(str(record.get("title") or "Título no disponible"))
        title = md_escape(re.sub(r"<[^>]+>", "", raw_title))
        doi = str(record.get("doi", "")).strip()
        journal_info = record.get("journalInfo", {}).get("journal", {})
        journal = md_escape(journal_info.get("title") or journal_info.get("medlineAbbreviation") or "Revista no indicada")
        journal_metric = record["_journal_metric"]
        date_value = record.get("firstPublicationDate") or record.get("pubYear") or "Fecha no indicada"
        authors = record.get("authorString") or "Autoría no indicada"
        abstract_html = str(record.get("abstractText", "")).replace("</h4>", ". ")
        abstract = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", abstract_html))).strip()
        pmid = record.get("pmid")
        pmcid = record.get("pmcid")
        types = ", ".join(publication_types(record)) or "No indicado"
        topic_names = record["_matched_topics"]
        topic_text = ", ".join(topic_names)
        model_text = md_escape(experimental_model(record))
        matched_terms = []
        combined = flat_text(record)
        for topic_name in topic_names:
            matched_terms.extend(term for term in config["topics"][topic_name]["match_terms"] if term.lower() in combined)
        matched_terms = list(dict.fromkeys(matched_terms))
        rationale = ("Resume en 2–3 frases los hallazgos y conclusiones principales del paper, destacando qué aporta de nuevo, "
                     "por qué importa para la biología o el tratamiento del PDAC y cualquier implicación relevante. "
                     "Básalo exclusivamente en el abstract; si no contiene información suficiente, indícalo explícitamente. "
                     "No describas por qué coincide con los criterios de búsqueda ni infieras resultados que el abstract no respalde.")
        lines += [
            f"### {index}. {title}",
            "",
            f"**Revista:** {journal} · **JIF {metrics['jif_year']}:** [{journal_metric['jif']}]({journal_metric['source']}) · **Publicado:** {date_value}  ",
            f"**Autores:** {md_escape(authors)}  ",
            f"**DOI:** [https://doi.org/{doi}](https://doi.org/{doi})  ",
            f"**Temas:** {topic_text} · **Tipo indexado:** {md_escape(types)}",
            f"**Modelo experimental:** {model_text}",
        ]
        if pmid:
            lines.append(f"**PubMed:** [PMID {pmid}](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)")
        if pmcid:
            lines.append(f"**Texto completo en PMC:** [PMCID {pmcid}](https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/)")
        lines += ["", f"**Por qué merece atención:** {rationale}", "", "**Abstract**", "", abstract, "", "---", ""]
    lines += [
        "## Criterios y límites",
        "",
        "- Cada tema (CAFs/estroma, metabolismo, ECM, etc.) debe aparecer en título/resumen junto con un anclaje explícito a cáncer pancreático/PDAC. Se excluye metabolismo pancreático general sin esa relación.",
        f"- Filtro de revista: solo títulos cuyo JIF {metrics['jif_year']} (JCR {metrics['jcr_release']}) alcanza {metrics['minimum_jif']:.0f}; las métricas y sus fuentes están en `journal_metrics.json`. Revistas desconocidas o con nombre ambiguo se excluyen (fail-closed). No se equipara otro indicador con el JIF.",
        "- Ventana basada en `FIRST_PDATE` (primera fecha de publicación registrada por Europe PMC), no en la fecha en que el artículo entró en PubMed.",
        "- Se exige DOI, abstract y tipo de publicación compatible con artículo de revista/investigación; se descartan tipos y señales textuales de review/opinión. La indexación puede etiquetar reviews de forma genérica; revisar el tipo editorial antes de citar.",
        "- ‘Por qué merece atención’ resume los hallazgos y conclusiones del abstract; no es una explicación de coincidencia con los criterios de búsqueda ni sustituye la lectura crítica del artículo.",
        "- ‘Modelo experimental’ identifica los modelos descritos explícitamente en el abstract (especie y tipo de ratón, células u organoides); para trabajos bioinformáticos indica la especie analizada. Si no puede determinarse, lo señala sin inferirla.",
        "- La cobertura depende de la indexación y puede tener retrasos. Las fuentes no son exhaustivas; se puede ampliar con búsquedas específicas por editorial/API.",
        "",
        f"*Generado automáticamente el {date.today().isoformat()}.*",
        "",
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return len(selected), raw_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, help="Inicio inclusivo YYYY-MM-DD (por defecto: 6 días antes de hoy)")
    parser.add_argument("--end", type=date.fromisoformat, help="Fin inclusivo YYYY-MM-DD (por defecto: hoy)")
    parser.add_argument("--out", type=Path, help="Ruta de salida Markdown")
    parser.add_argument("--page-size", type=int, default=1000, help="Máximo de registros por tema (Europe PMC, máximo 1000)")
    parser.add_argument("--config", type=Path, help="Ruta a config.json (por defecto, el incluido en el paquete)")
    parser.add_argument("--metrics", type=Path, help="Ruta a journal_metrics.json (por defecto, el incluido en el paquete)")
    args = parser.parse_args()
    end = args.end or date.today()
    start = args.start or (end - timedelta(days=6))
    if start > end:
        parser.error("--start debe ser anterior o igual a --end")
    if not 1 <= args.page_size <= 1000:
        parser.error("--page-size debe estar entre 1 y 1000")
    out = args.out or Path.cwd() / f"radar-{start.isoformat()}_{end.isoformat()}.md"
    try:
        count, raw = create_report(start, end, out, args.page_size, args.config, args.metrics)
    except (RuntimeError, OSError, ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Informe creado: {out}\nArtículos seleccionados: {count} (registros recuperados: {raw})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
