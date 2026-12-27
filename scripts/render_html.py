#!/usr/bin/env python3
"""Render the weekly Markdown digest as a self-contained, email-friendly HTML report."""
from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

ARTICLE_START = re.compile(r"^### (\d+)\. (.+)$", re.MULTILINE)
META = re.compile(r"\*\*Revista:\*\* (.*?) · \*\*JIF (\d+):\*\* \[(.*?)\]\((.*?)\) · \*\*Publicado:\*\* (.*?)\s*$")


def inline(text: str) -> str:
    text = html.escape(text, quote=True)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return text


def parse_articles(markdown: str) -> tuple[str, str, list[dict]]:
    intro_match = re.search(r"\*\*(\d+) artículos seleccionados\*\*", markdown)
    count = intro_match.group(1) if intro_match else "0"
    date_match = re.search(r"\*\*Ventana de publicación:\*\* (\d{4}-\d{2}-\d{2}) — (\d{4}-\d{2}-\d{2})", markdown)
    window = f"{date_match.group(1)} — {date_match.group(2)}" if date_match else "Informe semanal"
    matches = list(ARTICLE_START.finditer(markdown))
    articles = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else markdown.find("## Criterios y límites", match.end())
        if end < 0:
            end = len(markdown)
        block = markdown[match.end():end]
        title = html.unescape(match.group(2)).replace("&lt;", "<").replace("&gt;", ">")
        meta = META.search(block)
        journal, jif, jif_url, pub_date = ("Revista", "", "", "")
        if meta:
            journal, jif, jif_url, pub_date = meta.groups()
        doi_match = re.search(r"\*\*DOI:\*\* \[(https?://doi\.org/[^\]]+)\]\(\1\)", block)
        authors_match = re.search(r"\*\*Autores:\*\* (.+)", block)
        topics_match = re.search(r"\*\*Temas:\*\* (.*?) · \*\*Tipo indexado:", block)
        model_match = re.search(r"\*\*Modelo experimental:\*\* (.+)", block)
        reason_match = re.search(r"\*\*Por qué merece atención:\*\* (.+?)(?=\n\n\*\*Abstract\*\*)", block, re.S)
        abstract_match = re.search(r"\*\*Abstract\*\*\s*\n\n(.*?)(?=\n\n---\s*\n|\Z)", block, re.S)
        pmid_match = re.search(r"\*\*PubMed:\*\* \[PMID (\d+)\]\(([^)]+)\)", block)
        abstract = re.sub(r"\s+", " ", abstract_match.group(1)).strip() if abstract_match else "Abstract no disponible."
        pmid_html = f'<a href="{html.escape(pmid_match.group(2), quote=True)}" style="color:#315e57;text-decoration:underline">PubMed</a>' if pmid_match else ""
        doi_url = doi_match.group(1) if doi_match else "#"
        doi_label = doi_match.group(1).replace("https://doi.org/", "doi:") if doi_match else "DOI no disponible"
        topics = [item.strip() for item in (topics_match.group(1).split(",") if topics_match else [])]
        chips = "".join(f'<span style="display:inline-block;margin:3px 5px 3px 0;padding:5px 9px;border-radius:99px;background:#edf3ef;color:#315e57;font-family:Arial,sans-serif;font-size:11px">{html.escape(topic)}</span>' for topic in topics)
        reason = inline(re.sub(r"\s+", " ", reason_match.group(1)).strip()) if reason_match else "El abstract no aporta información suficiente para resumir sus conclusiones."
        journal_label = html.escape(journal)
        jif_link = f'<a href="{html.escape(jif_url, quote=True)}" style="color:#315e57;text-decoration:underline">JIF {jif}</a>' if jif else "JIF verificado ≥ 20"
        authors = html.escape(authors_match.group(1).strip()) if authors_match else ""
        articles.append({
            "number": match.group(1), "title": title, "journal": journal_label,
            "jif": jif_link, "date": html.escape(pub_date), "authors": authors,
            "doi_url": html.escape(doi_url, quote=True), "doi_label": html.escape(doi_label),
            "pmid": pmid_html, "chips": chips, "reason": reason,
            "model": html.escape(model_match.group(1).strip()) if model_match else "No especificado en el abstract",
            "abstract": html.escape(abstract),
        })
    return count, window, articles


def render(markdown_path: Path, output_path: Path) -> None:
    markdown = markdown_path.read_text(encoding="utf-8")
    count, window, articles = parse_articles(markdown)
    cards = []
    for article in articles:
        cards.append(f'''<tr><td style="padding:0 0 22px 0">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:separate;border-spacing:0;background:#ffffff;border:1px solid #e8e4df;border-radius:14px;overflow:hidden">
<tr><td style="padding:24px 25px 7px 25px;font-family:Arial,sans-serif;color:#b26956;font-size:11px;letter-spacing:1.6px;text-transform:uppercase">PAPER {article['number']} &nbsp;·&nbsp; {article['date']}</td></tr>
<tr><td style="padding:2px 25px 10px 25px;font-family:Georgia,'Times New Roman',serif;color:#173a37;font-size:22px;line-height:1.3;font-weight:bold">{html.escape(article['title'])}</td></tr>
<tr><td style="padding:0 25px 10px 25px;font-family:Arial,sans-serif;color:#596662;font-size:13px;line-height:1.7">{article['journal']} &nbsp;·&nbsp; {article['jif']}<br><span style="color:#78817d">{article['authors']}</span></td></tr>
<tr><td style="padding:0 25px 11px 25px">{article['chips']}</td></tr>
<tr><td style="padding:0 25px 12px 25px;font-family:Arial,sans-serif;color:#596662;font-size:12px;line-height:1.6"><strong>Modelo experimental:</strong> {article['model']}</td></tr>
<tr><td style="padding:0 25px 16px 25px;font-family:Arial,sans-serif;font-size:13px;line-height:1.65"><a href="{article['doi_url']}" style="color:#315e57;font-weight:bold;text-decoration:none">{article['doi_label']} ↗</a> &nbsp;&nbsp; {article['pmid']}</td></tr>
<tr><td style="padding:0 25px 18px 25px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td style="padding:14px 16px;background:#f7f3ed;border-left:3px solid #bb7c68;border-radius:4px;font-family:Arial,sans-serif;color:#394743;font-size:13px;line-height:1.7"><span style="color:#9a5a49;font-size:11px;letter-spacing:1.1px;text-transform:uppercase;font-weight:bold">Por qué merece atención</span><br>{article['reason']}</td></tr></table></td></tr>
<tr><td style="padding:0 25px 9px 25px;font-family:Arial,sans-serif;color:#173a37;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:bold">Abstract</td></tr>
<tr><td style="padding:0 25px 25px 25px;font-family:Georgia,'Times New Roman',serif;color:#46524e;font-size:14px;line-height:1.75">{article['abstract']}</td></tr>
</table></td></tr>''')
    article_html = "\n".join(cards)
    html_doc = f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>Pancreas Briefing · {window}</title></head>
<body style="margin:0;padding:0;background:#f2f0eb;-webkit-text-size-adjust:100%;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{count} artículos originales sobre PDAC seleccionados para la ventana {html.escape(window)}. DOI, motivos y abstracts completos.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;background:#f2f0eb"><tr><td align="center" style="padding:28px 12px 40px 12px">
<table role="presentation" width="700" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:700px;border-collapse:collapse">
<tr><td style="padding:0 0 18px 0;font-family:Arial,sans-serif;color:#60706a;font-size:11px;letter-spacing:2px;text-transform:uppercase">PDAC LITERATURE NOTE</td></tr>
<tr><td style="padding:34px 34px 31px 34px;background:#173a37;border-radius:16px 16px 0 0">
<div style="font-family:Arial,sans-serif;color:#d6b69b;font-size:11px;letter-spacing:2px;text-transform:uppercase">Pancreas research · {html.escape(window)}</div>
<div style="padding-top:13px;font-family:Georgia,'Times New Roman',serif;color:#fffaf2;font-size:35px;line-height:1.15;font-weight:bold">Lo nuevo en<br>cáncer pancreático</div>
<div style="padding-top:14px;font-family:Arial,sans-serif;color:#dce6df;font-size:14px;line-height:1.7">Selección de investigación original, filtrada por relevancia temática y revistas con JIF ≥ 20.</div>
</td></tr>
<tr><td style="padding:18px 26px;background:#e5ebe5;font-family:Arial,sans-serif;color:#315e57;font-size:12px;line-height:1.7"><strong>{count} papers seleccionados</strong> &nbsp;·&nbsp; JIF 2025 (JCR 2026) &nbsp;·&nbsp; Sin reviews ni opiniones</td></tr>
<tr><td style="padding:22px 0 0 0"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse">{article_html}</table></td></tr>
<tr><td style="padding:7px 8px 19px 8px;font-family:Arial,sans-serif;color:#6c7772;font-size:12px;line-height:1.7">Selección automatizada a partir de Europe PMC/PubMed. El apartado ‘Por qué merece atención’ resume hallazgos y conclusiones a partir del abstract; comprueba los artículos originales antes de citarlos.</td></tr>
<tr><td style="padding:17px 8px 0 8px;border-top:1px solid #d8d5cf;font-family:Arial,sans-serif;color:#7b817d;font-size:11px;line-height:1.7">Preparado con cuidado · Radar PDAC<br>DOI enlazados a la fuente editorial; JIF enlazado a su fuente de métricas.</td></tr>
</table></td></tr></table></body></html>'''
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_doc, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path, help="Informe Markdown de entrada")
    parser.add_argument("--out", type=Path, help="Ruta HTML (por defecto, junto al Markdown con extensión .html)")
    args = parser.parse_args()
    output = args.out or args.markdown.with_suffix(".html")
    render(args.markdown, output)
    print(f"HTML creado: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
