"""Transforma o site gerado num site de PRÉ-VISUALIZAÇÃO (ambiente de teste do branch dev).

Corre depois de `scripts/splash.py`, só no workflow "Publicar site de teste (dev)":
    python scripts/ambiente_dev.py dist

O que muda em relação ao site oficial:
  - CNAME passa a dev.myowncity.net (o site oficial continua em myowncity.net);
  - faixa "AMBIENTE DE TESTE" no topo e "[TESTE]" no título do separador;
  - não entra no Google: noindex em todas as páginas, robots.txt a bloquear tudo, sem sitemap;
  - sem estatísticas, para não misturar visitas de teste com as visitas reais.

Os dados (Supabase) são os mesmos do site oficial: só se lê, por isso é seguro.
"""

import re
import sys
from pathlib import Path

DOMINIO = "dev.myowncity.net"
MARCA = "<!-- ambiente-dev -->"
NOINDEX = '<meta name="robots" content="noindex, nofollow">'
FAIXA = (
    f"{MARCA}\n"
    '<div style="position:fixed;top:0;left:50%;transform:translateX(-50%);z-index:2147483647;'
    "background:#F9C441;color:#0A0A0A;font:600 11px/1 system-ui,sans-serif;letter-spacing:.08em;"
    'padding:4px 10px;border-radius:0 0 6px 6px;pointer-events:none">AMBIENTE DE TESTE</div>'
)
_ESTATISTICAS = re.compile(r"<script[^>]*cloudflareinsights\.com[^>]*></script>\s*")
_TITULO = re.compile(r"<title>(?!\[TESTE\])")


def adaptar_html(html: str, com_faixa: bool) -> str:
    """Aplica as mudanças de uma página. Pode correr várias vezes sem duplicar nada."""
    html = _ESTATISTICAS.sub("", html)
    if NOINDEX not in html and "</head>" in html:
        html = html.replace("</head>", f"{NOINDEX}\n</head>", 1)
    html = _TITULO.sub("<title>[TESTE] ", html, count=1)
    if com_faixa and MARCA not in html and "</body>" in html:
        html = html.replace("</body>", f"{FAIXA}\n</body>", 1)
    return html


def aplicar(pasta: Path) -> list[str]:
    feitas = []
    for pagina in sorted(pasta.rglob("*.html")):
        texto = pagina.read_text(encoding="utf-8")
        com_faixa = pagina.parent == pasta and pagina.name in ("index.html", "404.html")
        novo = adaptar_html(texto, com_faixa)
        if novo != texto:
            pagina.write_text(novo, encoding="utf-8")
            feitas.append(str(pagina.relative_to(pasta)))
    (pasta / "CNAME").write_text(DOMINIO + "\n", encoding="utf-8")
    (pasta / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (pasta / "sitemap.xml").unlink(missing_ok=True)
    return feitas
  

def main(argv: list[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print(__doc__)
        return 1
    pasta = Path(argv[0])
    feitas = aplicar(pasta)
    print(f"ambiente de teste: {len(feitas)} páginas adaptadas, CNAME {DOMINIO}, sem indexação")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
