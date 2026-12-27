---
name: pdac-literature-radar
description: Busca, filtra y prepara un radar reproducible de artículos originales sobre cáncer pancreático/PDAC en Markdown y HTML autocontenido. Úsala para ejecutar o revisar una ventana de literatura semanal; no envía correo.
compatibility: Python 3.10+ y acceso HTTPS a Europe PMC.
---

# Radar de literatura PDAC

Genera un informe Markdown y un HTML autocontenido para una ventana inclusiva de fechas. Este paquete es independiente del sistema de correo: **nunca envíes correos ni accedas a credenciales**.

## Parámetros de ejecución

La solicitud debe indicar `--start YYYY-MM-DD` y `--end YYYY-MM-DD` si el período está programado. Si no se indican, usa los últimos siete días incluyendo hoy. Guarda ambos formatos en la ubicación de salida solicitada; si no se especifica, usa el directorio de trabajo actual.

Desde esta carpeta, ejecuta:

```bash
python3 scripts/paper_watch.py --start AAAA-MM-DD --end AAAA-MM-DD --out /ruta/salida/radar-AAAA-MM-DD_AAAA-MM-DD.md
python3 scripts/render_html.py /ruta/salida/radar-AAAA-MM-DD_AAAA-MM-DD.md
```

La segunda orden crea el `.html` hermano. Requiere Python 3.10+ (biblioteca estándar); el generador necesita Internet para Europe PMC. Las consultas y los datos JIF se incluyen en `config.json` y `journal_metrics.json`.

## Criterios obligatorios

1. Inspecciona el informe Markdown completo. Conserva sólo investigaciones originales explícitamente relacionadas con PDAC/cáncer pancreático, con DOI y abstract, y revista con JIF verificado ≥20 según `journal_metrics.json`.
2. Europe PMC puede etiquetar comentarios/editoriales como `Journal Article`. Excluye comentarios, perspectivas, noticias/editoriales y textos que principalmente describan otro artículo (por ejemplo, “In this issue of …”, en tercera persona y sin métodos/resultados propios). Si el abstract menciona un commentary, comprueba que sí presenta métodos/resultados propios. Ante ambigüedad, excluye y anota la limitación.
3. No inventes ni completes datos bibliográficos. Mantén abstracts íntegros tal como los produce el generador; no los resumas ni reescribas.
4. Para cada artículo, añade “Modelo experimental” con los modelos explícitos del abstract: si usa ratón, indica el tipo (p. ej., singénico, xenoinjerto/PDX, ortotópico o genéticamente modificado); si usa células, indica el tipo o línea cuando se identifique; si es bioinformático, indica si analiza datos humanos, de ratón o ambos. Puede haber más de un modelo. No deduzcas la especie o el modelo por el tema; si el abstract no lo especifica, escribe “No especificado en el abstract”.
5. Si excluyes artículos del Markdown generado, actualiza el contador y renumera encabezados; conserva los contadores de candidatos/registros y explica la exclusión en “Criterios y límites”.
6. Ejecuta `python3 -m unittest discover -s tests -v` desde esta carpeta. Renderiza el HTML y verifica que período, número de artículos, títulos, DOI y etiquetas de modelo coincidan con el Markdown; confirma que no aparecen exclusiones editoriales y que el documento no depende de recursos externos.
7. Si una verificación falla, faltan datos o hay dudas, detén el proceso y comunica estado bloqueado. No suavices criterios para obtener resultados.

## Respuesta de ejecución

Indica período, número de artículos, rutas Markdown/HTML y verificaciones realizadas. No declares envío: el correo es un proyecto aparte que sólo recibe archivos ya generados.