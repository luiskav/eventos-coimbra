"""Ecrã de carregamento animado do site (bloco G, passo 25).

O `flet publish` gera um index.html que mostra uma imagem parada enquanto o
browser descarrega o motor do Flutter, e depois um ecrã do próprio Flet enquanto
descarrega o Python. Juntos, são os segundos mais longos do arranque.

Este script, corrido a seguir ao `flet publish`, acrescenta ao index.html:
  1. um ecrã preto com o logótipo e um anel dourado a rodar, por cima de tudo;
  2. um pequeno script que só o retira quando a app em Python envia a primeira
     mensagem (ou seja, quando o ecrã de arranque da app já está desenhado).

Uso:  python scripts/splash.py dist/index.html
Se o index.html não tiver o formato esperado, não altera nada e avisa (código 0),
para nunca impedir a publicação do site.
"""

import base64
import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MARCA = "<!-- splash-eventos -->"
TEMPO_MAXIMO_MS = 90_000  # rede de segurança: retira o ecrã ao fim de 90 s


def _cores() -> dict:
    cfg = json.loads((RAIZ / "src" / "conf" / "config.json").read_text(encoding="utf-8"))
    return {
        "fundo": cfg.get("cor_fundo", "#0A0A0A"),
        "superficie": cfg.get("cor_superficie", "#161618"),
        "superficie_2": cfg.get("cor_superficie_2", "#1F1F22"),
        "texto": cfg.get("cor_texto", "#F5F5F7"),
        "texto_2": cfg.get("cor_texto_2", "#8E8E93"),
        "destaque": cfg.get("cor_destaque", "#F9C441"),
        "nome": cfg.get("nome", "Eventos"),
        "frases": [f for f in cfg.get("frases_sobre", []) if f],
        "frases_en": [f for f in cfg.get("frases_sobre_en", []) if f],
    }


def estilo(c: dict) -> str:
    return f"""{MARCA}
<style>
  html, body {{ background: {c['fundo']}; }}
  #loading {{ background: {c['fundo']} !important; }}
  #loading img {{ display: none; }}
  #ec-splash {{ position: fixed; inset: 0; z-index: 2147483647; background: {c['fundo']};
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 22px; font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto,
    sans-serif; transition: opacity .35s ease; }}
  #ec-splash.ec-sai {{ opacity: 0; pointer-events: none; }}
  #ec-splash .ec-nome {{ color: {c['texto_2']}; font-size: 15px; font-weight: 600;
    letter-spacing: .4px; text-align: center; }}
  #ec-splash .ec-frase {{ color: {c['texto']}; font-size: clamp(22px, 6vw, 30px);
    font-weight: 700; line-height: 1.2; letter-spacing: -.4px; margin-top: 10px;
    text-align: center; max-width: 420px; padding: 0 24px; min-height: 72px; }}
  /* o ponto amarelo dá uma volta ao bloco e para no canto, como no ícone */
  @keyframes ec-roda {{ 0% {{ transform: rotate(0deg); }}
    75%, 100% {{ transform: rotate(360deg); }} }}
  #ec-splash .ec-orbita {{ transform-origin: 60px 60px;
    animation: ec-roda 1.6s cubic-bezier(.65, 0, .35, 1) infinite; }}
  @media (prefers-reduced-motion: reduce) {{
    #ec-splash .ec-orbita {{ animation: none; }}
  }}
</style>"""


# O bloco com o C (sem o ponto, que é desenhado à parte para rodar), embutido em base64.
# Gerado por scripts/icone.py. PONTO: centro x, centro y, raio e contorno, numa caixa de 120.
MARCA = base64.b64encode((Path(__file__).parent / "marca_splash.png").read_bytes()).decode()
PONTO = (86.67, 30.67, 9.33, 4)


def _primeira(frases) -> str:
    return next((f for f in frases or [] if f), "")


def ecra(c: dict) -> str:
    return f"""<div id="ec-splash" role="status" aria-label="A carregar">
  <svg width="156" height="156" viewBox="-6 -6 132 132" aria-hidden="true">
    <circle cx="60" cy="60" r="39.6" fill="none" stroke="{c['superficie_2']}" stroke-width="2"/>
    <image href="data:image/png;base64,{MARCA}" x="28" y="28" width="64" height="64"/>
    <g class="ec-orbita">
      <circle cx="{PONTO[0]}" cy="{PONTO[1]}" r="{PONTO[2] + PONTO[3]}" fill="{c['fundo']}"/>
      <circle cx="{PONTO[0]}" cy="{PONTO[1]}" r="{PONTO[2]}" fill="{c['destaque']}"/>
    </g>
  </svg>
  <div>
    <div class="ec-nome">{c['nome']}</div>
    <div class="ec-frase" id="ec-frase">{html.escape(_primeira(c.get("frases")))}</div>
  </div>
</div>
<script>
// Uma só frase enquanto a app carrega: a 1.a de frases_sobre (ou de frases_sobre_en,
// se a língua for inglês: a escolhida na app, guardada no browser, ou a do browser).
(function () {{
  var en = {json.dumps(_primeira(c.get("frases_en")), ensure_ascii=False).replace("</", "<\\/")};
  var e = document.getElementById("ec-frase");
  if (!e || !en) return;
  var lingua = "";
  try {{ lingua = (localStorage.getItem("flutter.eventos.idioma") || "").replace(/"/g, ""); }}
  catch (erro) {{}}
  if (!lingua) lingua = (navigator.language || "pt").toLowerCase().indexOf("pt") === 0
    ? "pt" : "en";
  if (lingua === "en") e.textContent = en;
}})();
</script>"""


SCRIPT = f"""<script>
(function () {{
  var fechado = false;
  function fechar() {{
    if (fechado) return;
    fechado = true;
    var e = document.getElementById("ec-splash");
    if (!e) return;
    e.classList.add("ec-sai");
    setTimeout(function () {{ e.remove(); }}, 400);
  }}
  // O python.js define jsConnect; envolvemo-lo para saber quando o Python fala pela 1.a vez.
  var original = globalThis.jsConnect;
  if (typeof original === "function") {{
    globalThis.jsConnect = function (appId, args, dartOnMessage) {{
      var primeira = true;
      var envolvida = function (dados) {{
        if (primeira) {{ primeira = false; setTimeout(fechar, 150); }}
        return dartOnMessage(dados);
      }};
      return original(appId, args, envolvida).catch(function (erro) {{
        fechar();
        throw erro;
      }});
    }};
  }} else {{
    window.addEventListener("flutter-first-frame", fechar, {{ once: true }});
  }}
  setTimeout(fechar, {TEMPO_MAXIMO_MS});
}})();
</script>"""


def aplicar(html: str, cores: dict | None = None) -> tuple[str, str]:
    """Devolve (html novo, mensagem). Se não reconhecer o ficheiro, devolve-o igual."""
    if MARCA in html:
        return html, "já tinha o ecrã de carregamento; nada a fazer"
    pontos = ['<script src="python.js"></script>', "</head>", "<body>"]
    if any(p not in html for p in pontos):
        return html, "AVISO: index.html com formato inesperado; ficou o carregamento original"
    c = cores or _cores()
    html = html.replace('<script src="python.js"></script>',
                        '<script src="python.js"></script>\n' + SCRIPT, 1)
    html = html.replace("</head>", estilo(c) + "\n</head>", 1)
    html = html.replace("<body>", "<body>\n" + ecra(c), 1)
    html = sem_traducao(html)
    return html, "ecrã de carregamento animado acrescentado"


def sem_traducao(html: str) -> str:
    """Diz ao browser que a página é em português e que não a deve traduzir.

    O index.html do Flet vem sem língua, por isso o Chrome adivinha e pergunta várias
    vezes se a quer traduzir. A app já tem a sua própria escolha PT | EN, e a tradução
    automática não funciona no Flutter (desenha tudo num canvas)."""
    if not re.search(r"<html\b[^>]*\blang=", html):
        html = re.sub(r"<html\b", '<html lang="pt-PT" translate="no"', html, count=1)
    if 'name="google"' not in html:
        html = html.replace("</head>", '<meta name="google" content="notranslate">\n</head>', 1)
    return html


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 1
    caminho = Path(argv[0])
    novo, mensagem = aplicar(caminho.read_text(encoding="utf-8"))
    caminho.write_text(novo, encoding="utf-8")
    print(f"{caminho}: {mensagem}")
    # Versão beta: páginas legais ao lado do index.html (privacidade.html, termos.html)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from paginas_legais import gerar

    for f in gerar(caminho.parent):
        print(f"gerada: {f}")
    # Endereços próprios (ex.: /evento/123): o GitHub Pages não conhece estes caminhos e
    # mostra o 404.html; sendo uma cópia do index.html, a app abre no ecrã certo.
    (caminho.parent / "404.html").write_text(novo, encoding="utf-8")
    print(f"gerado: {caminho.parent / '404.html'}")
    # Ideia 4 do Palcus: agenda.html, evento/<id>.html, sitemap.xml, robots.txt e Open Graph
    from seo import gerar as gerar_seo

    try:
        for f in gerar_seo(caminho.parent):
            print(f"gerado: {f}")
    except Exception as erro:  # nunca impede a publicação do site
        print(f"seo: falhou ({erro}); o site publica-se sem as páginas extra")
    # Ícones e imagens: o `--assets src/assets` do workflow é lido a partir da pasta
    # src/ (procura src/src/assets) e não copia nada; o site ficava com o ícone do Flet.
    for f in copiar_assets(caminho.parent):
        print(f"copiado: {f}")
    try:  # A2: myowncity.net/app (um só link para partilhar a app)
        from pagina_app import gerar as gerar_pagina_app

        print(f"gerado: {gerar_pagina_app(caminho.parent)}")
    except Exception as erro:  # nunca impede a publicação do site
        print(f"pagina /app: falhou ({erro})")
    remoto = escrever_config_remoto(caminho.parent)
    if remoto:
        print(f"gerado: {remoto}")
    cname = escrever_cname(caminho.parent)
    if cname:
        print(f"gerado: {cname}")
    n = juntar_estatisticas(caminho.parent)
    if n:
        print(f"estatísticas: Cloudflare Web Analytics em {n} páginas")
    return 0


def snippet_estatisticas(token: str) -> str:
    """Cloudflare Web Analytics: sem cookies nem dados pessoais (não precisa de aviso de
    consentimento). spa=true conta também as mudanças de ecrã dentro da app."""
    beacon = json.dumps({"token": token, "spa": True})
    return ("<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" "
            f"data-cf-beacon='{beacon}'></script>")


def juntar_estatisticas(pasta: Path, token: str | None = None) -> int:
    """Põe o script das estatísticas em todas as páginas .html do site (app, agenda,
    eventos, páginas legais). Sem token no config.json não faz nada."""
    if token is None:
        cfg = json.loads((RAIZ / "src" / "conf" / "config.json").read_text(encoding="utf-8"))
        token = cfg.get("cloudflare_analytics", "")
    if not token or not re.fullmatch(r"[0-9a-fA-F]{32}", token):
        return 0
    script, feitas = snippet_estatisticas(token), 0
    for pagina in pasta.rglob("*.html"):
        texto = pagina.read_text(encoding="utf-8")
        if "cloudflareinsights.com" in texto or "</head>" not in texto:
            continue
        pagina.write_text(texto.replace("</head>", f"{script}\n</head>", 1), encoding="utf-8")
        feitas += 1
    return feitas


def copiar_assets(pasta: Path) -> list[Path]:
    """Copia src/assets (favicon.png, icons/, marca.png...) para a pasta do site."""
    import shutil

    origem = RAIZ / "src" / "assets"
    if not origem.is_dir():
        return []
    shutil.copytree(origem, pasta, dirs_exist_ok=True)
    return [pasta / f.relative_to(origem) for f in sorted(origem.rglob("*")) if f.is_file()
            and f.parent == origem]


def escrever_config_remoto(pasta: Path) -> Path | None:
    """config-remoto.json: o que a app Android lê ao arrancar (textos, categorias, aviso...).
    Sai do mesmo config.json; mudar esse ficheiro e publicar o site chega às apps já
    instaladas, sem nova versão na Play Store."""
    sys.path.insert(0, str(RAIZ / "src"))
    try:
        import remoto

        cfg = json.loads((RAIZ / "src" / "conf" / "config.json").read_text(encoding="utf-8"))
        destino = pasta / remoto.NOME_FICHEIRO
        destino.write_text(remoto.ficheiro_remoto(cfg), encoding="utf-8")
        return destino
    except Exception as erro:  # nunca impede a publicação do site
        print(f"config remota: falhou ({erro})")
        return None


def escrever_cname(pasta: Path) -> Path | None:
    """Domínio próprio (ex.: myowncity.net) a partir do url_site do config.json."""
    from urllib.parse import urlparse

    cfg = json.loads((RAIZ / "src" / "conf" / "config.json").read_text(encoding="utf-8"))
    dominio = urlparse(cfg.get("url_site", "")).hostname or ""
    if not dominio or dominio.endswith("github.io"):
        return None
    destino = pasta / "CNAME"
    destino.write_text(dominio + "\n", encoding="utf-8")
    return destino


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
