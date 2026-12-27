# pdac-literature-radar

Skill portable de Pi para consultar literatura PDAC en Europe PMC y producir informes Markdown y HTML autocontenidos. No incluye ni realiza envíos de correo.

## Contenido

- `SKILL.md`: instrucciones de uso/revisión para Pi.
- `scripts/paper_watch.py`: búsqueda, filtros y salida Markdown.
- `scripts/render_html.py`: conversión a HTML de correo sin recursos remotos.
- `config.json`, `journal_metrics.json`: búsquedas, políticas y métricas verificadas.
- `tests/`: pruebas unitarias.

## Requisitos

Python 3.10+ y acceso HTTPS a Europe PMC para generar un informe. No requiere paquetes Python externos. El renderizado HTML y las pruebas funcionan sin Internet.

## Uso directo

Desde cualquier directorio, con la ruta absoluta a la skill:

```bash
python3 /opt/pi/skills/pdac-literature-radar/scripts/paper_watch.py \
  --start 2026-10-31 --end 2026-11-06 \
  --out /srv/pdac-reports/radar-2026-10-31_2026-11-06.md
python3 /opt/pi/skills/pdac-literature-radar/scripts/render_html.py \
  /srv/pdac-reports/radar-2026-10-31_2026-11-06.md
```

El HTML queda junto al Markdown con la misma base. Sin `--out`, el generador escribe en el directorio de trabajo actual; sin fechas, toma los últimos siete días inclusive. Opciones adicionales: `--page-size`, `--config`, `--metrics`; consulta `--help`.

## Integración con Pi/cron

Instala la carpeta en una ruta que Pi pueda leer, por ejemplo `~/.pi/agent/skills/pdac-literature-radar/`. La instalación de usuario hace la skill disponible al iniciar Pi. Para cron, usa `pi --print --no-session` y fuerza la skill con `/skill:pdac-literature-radar ...`; define explícitamente período y rutas absolutas. Ejemplo orientativo:

```cron
0 8 * * 4 cd /srv/pdac && /usr/local/bin/pi --print --no-session \
  '/skill:pdac-literature-radar Genera y revisa el radar del período AAAA-MM-DD a AAAA-MM-DD; guarda los archivos en /srv/pdac/reports. No envíes correo.' \
  >> /srv/pdac/logs/radar.log 2>&1
```

Adapta ejecutable, fechas, zona horaria, entorno, logs y límites de sesión al servidor. Cron debe conservar configuración/autorización del proveedor de modelo que use Pi; este paquete no gestiona esa autenticación. La skill requiere red para Europe PMC. No contiene wrapper cron específico ni credenciales.

## Pruebas

```bash
cd /opt/pi/skills/pdac-literature-radar
python3 -m unittest discover -s tests -v
```

Las pruebas son locales y no envían correo ni llaman a Europe PMC.
