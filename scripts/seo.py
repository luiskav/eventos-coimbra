"""Site encontrável no Google (ideia 4 do Palcus).

A app web é desenhada num <canvas>, por isso o Google não consegue ler os eventos.
Este script corre no deploy (é chamado pelo scripts/splash.py) e junta ao site:

- agenda.html        lista simples dos próximos eventos, em HTML normal, com os
                     dados estruturados (schema.org/Event) que o Google usa
- evento/<id>.html   uma cópia do index.html por evento, com o título, a descrição
                     e a imagem do evento no <head>: o Google indexa cada evento e o
                     WhatsApp/Facebook mostram a pré-visualização certa. Quem abre o
                     link vê a app no ecrã desse evento (o GitHub Pages serve
                     /evento/123 a partir de evento/123.html)
- sitemap.xml e robots.txt
- no index.html e 404.html: descrição, Open Graph e um link para agenda.html

Os eventos vêm do Supabase com a chave pública (anon), lida do src/conf/secrets.json
que o workflow já gera. Sem ligação, faz só o que não precisa de eventos.
"""

import html
import json
import re
import sys
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
LISBOA = ZoneInfo("Europe/Lisbon")
CAMPOS = "id,titulo,inicio,fim,local,categoria,preco,descricao,url,imagem,permanente"
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


# ----- dados -----
def _config() -> dict:
    return json.loads((RAIZ / "src" / "conf" / "config.json").read_text(encoding="utf-8"))


def _segredos() -> dict:
    caminho = RAIZ / "src" / "conf" / "secrets.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}


def buscar_eventos(url: str, chave: str, dias: int, agora: datetime | None = None,
                   abrir=urllib.request.urlopen) -> list[dict]:
    """Mesma consulta da app: o que decorre de hoje até daqui a `dias` dias."""
    agora = agora or datetime.now(UTC)
    desde = (agora - timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ate = (agora + timedelta(days=dias + 1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    consulta = urlencode([
        ("select", CAMPOS), ("inicio", f"lt.{ate}"),
        ("or", f"(permanente.is.true,inicio.gte.{desde},fim.gte.{desde})"),
        ("order", "inicio.asc"), ("limit", "1000"),
    ])
    pedido = urllib.request.Request(f"{url.rstrip('/')}/rest/v1/events?{consulta}",
                                    headers={"apikey": chave, "Authorization": f"Bearer {chave}"})
    with abrir(pedido, timeout=30) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def _data(valor: str | None) -> datetime | None:
    if not valor:
        return None
    return datetime.fromisoformat(valor.replace("Z", "+00:00")).astimezone(LISBOA)


def _quando(ev: dict) -> str:
    inicio = _data(ev["inicio"])
    texto = f"{DIAS[inicio.weekday()]}, {inicio.day} de {MESES[inicio.month - 1]}"
    if ev.get("permanente"):
        return "em exposição permanente"
    fim = _data(ev.get("fim"))
    if fim and fim.date() > inicio.date() and inicio.date() < datetime.now(LISBOA).date():
        return f"até {fim.day} de {MESES[fim.month - 1]}"
    if inicio.hour or inicio.minute:
        texto += f", {inicio:%H:%M}"
    return texto


def _base(cfg: dict) -> str:
    return (cfg.get("url_site") or "").rstrip("/")


def _resumo(ev: dict) -> str:
    partes = [_quando(ev), ev.get("local") or ""]
    if ev.get("preco"):
        partes.append(ev["preco"])
    texto = " · ".join(p for p in partes if p)
    if ev.get("descricao"):
        texto += ". " + ev["descricao"]
    return texto[:200]


def dados_estruturados(ev: dict, cfg: dict) -> dict:
    """schema.org/Event: é o que o Google usa para mostrar eventos nas pesquisas."""
    item = {
        "@context": "https://schema.org", "@type": "Event",
        "name": ev["titulo"],
        "startDate": _data(ev["inicio"]).isoformat(),
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "eventStatus": "https://schema.org/EventScheduled",
        "location": {"@type": "Place", "name": ev.get("local") or cfg.get("cidade", ""),
                     "address": {"@type": "PostalAddress",
                                 "addressLocality": cfg.get("cidade", ""),
                                 "addressCountry": "PT"}},
        "url": f"{_base(cfg)}/evento/{ev['id']}",
    }
    if ev.get("fim"):
        item["endDate"] = _data(ev["fim"]).isoformat()
    if ev.get("descricao"):
        item["description"] = ev["descricao"]
    item["image"] = [_imagem(cfg, ev)]
    return item


# ----- páginas -----
def _estilo(cfg: dict) -> str:
    return f"""<style>
  body {{ margin: 0; background: {cfg.get('cor_fundo', '#0A0A0A')};
    color: {cfg.get('cor_texto', '#F5F5F7')};
    font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif; }}
  main {{ max-width: 760px; margin: 0 auto; padding: 36px 20px 64px; }}
  h1 {{ font-size: 34px; letter-spacing: -.5px; margin: 0 0 6px; }}
  h2 {{ font-size: 15px; text-transform: uppercase; letter-spacing: 1px; margin: 32px 0 10px;
    color: {cfg.get('cor_destaque', '#F9C441')}; }}
  a {{ color: inherit; text-decoration: none; }}
  .ev {{ display: block; background: {cfg.get('cor_superficie', '#161618')};
    border-radius: 16px; padding: 14px 16px; margin: 8px 0; }}
  .ev strong {{ display: block; font-size: 17px; }}
  .ev span, p {{ color: {cfg.get('cor_texto_2', '#8E8E93')}; font-size: 14px; }}
  .botao {{ display: inline-block; background: {cfg.get('cor_destaque', '#F9C441')};
    color: {cfg.get('cor_fundo', '#0A0A0A')}; padding: 10px 18px; border-radius: 999px;
    font-weight: 600; }}
</style>"""


def pagina_agenda(eventos: list[dict], cfg: dict) -> str:
    nome, cidade = cfg.get("nome", ""), cfg.get("cidade", "")
    hoje = datetime.now(LISBOA).date()
    a_decorrer = [e for e in eventos if e.get("permanente") or _data(e["inicio"]).date() < hoje]
    eventos = a_decorrer + [e for e in eventos if e not in a_decorrer]
    blocos, dia_atual = [], None
    for ev in eventos:
        inicio = _data(ev["inicio"])
        dia = "Em exposição / a decorrer" if ev in a_decorrer else \
            f"{DIAS[inicio.weekday()].capitalize()}, {inicio.day} de {MESES[inicio.month - 1]}"
        if dia != dia_atual:
            blocos.append(f"<h2>{html.escape(dia)}</h2>")
            dia_atual = dia
        linha = " · ".join(p for p in [_quando(ev), ev.get("local"), ev.get("preco")] if p)
        blocos.append(
            f'<a class="ev" href="evento/{ev["id"]}"><strong>{html.escape(ev["titulo"])}</strong>'
            f"<span>{html.escape(linha)}</span></a>")
    ld = json.dumps([dados_estruturados(e, cfg) for e in eventos],
                    ensure_ascii=False).replace("</", "<\\/")
    titulo = f"Agenda de {cidade}: concertos, teatro, desporto, cinema e exposições — {nome}"
    descricao = f"O que fazer em {cidade} hoje e nos próximos dias. {cfg.get('slogan', '')}"
    return f"""<!DOCTYPE html>
<html lang="pt-PT"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titulo)}</title>
<meta name="description" content="{html.escape(descricao)}">
<link rel="canonical" href="{_base(cfg)}/agenda.html">
{_meta_og(cfg, titulo, descricao, f"{_base(cfg)}/agenda.html")}
{_estilo(cfg)}
<script type="application/ld+json">{ld}</script>
</head><body><main>
<h1>Agenda de {html.escape(cidade)}</h1>
<p>{len(eventos)} eventos nos próximos dias. Atualizada todas as manhãs.</p>
<p><a class="botao" href="./">Abrir a app {html.escape(nome)}</a></p>
{chr(10).join(blocos)}
<p>A informação vem dos sites das salas e entidades. Confirma sempre na fonte.
<a href="privacidade.html">Privacidade</a> · <a href="termos.html">Termos</a></p>
</main></body></html>
"""


def _imagem(cfg: dict, ev: dict) -> str:
    """A imagem do evento ou, se não tiver, a da categoria (copiada de src/assets)."""
    if ev.get("imagem"):
        return ev["imagem"]
    categoria = ev.get("categoria") or "outro"
    if not (RAIZ / "src" / "assets" / "categorias" / f"{categoria}.jpg").exists():
        categoria = "outro"
    return f"{_base(cfg)}/categorias/{categoria}.jpg"


# Imagem de partilha do site (Facebook, WhatsApp, LinkedIn...): 1200×630, o tamanho que
# o Facebook mostra em grande. Ao mudar o desenho, mudar também o NOME do ficheiro: o
# Facebook guarda a imagem em cache semanas e só vai buscar a nova se o endereço mudar.
IMAGEM_PARTILHA = "partilha.jpg"
IMAGEM_PARTILHA_MEDIDAS = (1200, 630)


def _meta_og(cfg: dict, titulo: str, descricao: str, url: str, imagem: str = "") -> str:
    pares = [("og:type", "website"), ("og:site_name", cfg.get("nome", "")),
             ("og:title", titulo), ("og:description", descricao), ("og:url", url)]
    if imagem:
        pares.append(("og:image", imagem))
    else:
        largura, altura = IMAGEM_PARTILHA_MEDIDAS
        pares += [("og:image", f"{_base(cfg)}/{IMAGEM_PARTILHA}"),
                  ("og:image:type", "image/jpeg"),
                  ("og:image:width", str(largura)), ("og:image:height", str(altura)),
                  ("og:image:alt", cfg.get("nome", ""))]
    pares.append(("og:locale", "pt_PT"))
    linhas = [f'<meta property="{p}" content="{html.escape(v)}">' for p, v in pares]
    linhas.append('<meta name="twitter:card" content="summary_large_image">')
    return "\n".join(linhas)


def _trocar_cabecalho(index_html: str, titulo: str, descricao: str, extra: str) -> str:
    """Troca o <title> e a descrição do index.html do Flet e junta `extra` ao <head>."""
    novo = re.sub(r"<title>.*?</title>", f"<title>{html.escape(titulo)}</title>", index_html,
                  count=1, flags=re.S)
    novo = re.sub(r'<meta name="description"[^>]*>', "", novo, count=1)
    meta = f'<meta name="description" content="{html.escape(descricao)}">\n{extra}\n'
    # Logo no INÍCIO do <head> (a seguir ao charset): o Facebook só lê o princípio da
    # página (pede-a aos bocados, resposta 206) e, no fim do <head>, depois dos scripts
    # e estilos do Flet, não chegava a ver o og:image e usava a primeira imagem da página.
    charset = re.search(r"<meta charset=[^>]*>", novo, flags=re.I)
    if charset:
        return novo[:charset.end()] + "\n" + meta + novo[charset.end():]
    cabeca = re.search(r"<head[^>]*>", novo, flags=re.I)
    if cabeca:
        return novo[:cabeca.end()] + "\n" + meta + novo[cabeca.end():]
    return novo.replace("</head>", meta + "</head>", 1)


def _noscript(conteudo: str) -> str:
    return f"<noscript>{conteudo}</noscript>"


def preparar_index(index_html: str, cfg: dict) -> str:
    nome = cfg.get("nome", "")
    titulo = f"{nome} — {cfg.get('slogan', '')}".strip(" —")
    descricao = (cfg.get("texto_sobre") or cfg.get("slogan") or "")[:200]
    extra = (_meta_og(cfg, titulo, descricao, f"{_base(cfg)}/")
             + f'\n<link rel="canonical" href="{_base(cfg)}/">')
    novo = _trocar_cabecalho(index_html, titulo, descricao, extra)
    ligacao = _noscript(f'<a href="agenda.html">Agenda de {html.escape(cfg.get("cidade", ""))}'
                        "</a>")
    return novo.replace("<body>", "<body>" + ligacao, 1) if "<body>" in novo else novo


def pagina_evento(index_html: str, ev: dict, cfg: dict) -> str:
    """O index.html (a app) com o cabeçalho deste evento."""
    titulo = f"{ev['titulo']} — {cfg.get('nome', '')}"
    descricao = _resumo(ev)
    url = f"{_base(cfg)}/evento/{ev['id']}"
    ld = json.dumps(dados_estruturados(ev, cfg), ensure_ascii=False).replace("</", "<\\/")
    extra = (_meta_og(cfg, ev["titulo"], descricao, url, _imagem(cfg, ev))
             + f'\n<link rel="canonical" href="{url}">'
             + f'\n<script type="application/ld+json">{ld}</script>')
    novo = _trocar_cabecalho(index_html, titulo, descricao, extra)
    texto = _noscript(f"<h1>{html.escape(ev['titulo'])}</h1><p>{html.escape(descricao)}</p>"
                      '<a href="../agenda.html">Agenda</a>')
    return novo.replace("<body>", "<body>" + texto, 1) if "<body>" in novo else novo


def sitemap(cfg: dict, eventos: list[dict], hoje: str) -> str:
    base = _base(cfg)
    urls = [(f"{base}/", "daily"), (f"{base}/agenda.html", "daily"),
            (f"{base}/privacidade.html", "yearly"), (f"{base}/termos.html", "yearly"),
            (f"{base}/privacy.html", "yearly"), (f"{base}/terms.html", "yearly")]
    urls += [(f"{base}/evento/{e['id']}", "weekly") for e in eventos]
    itens = "\n".join(f"  <url><loc>{html.escape(u)}</loc><lastmod>{hoje}</lastmod>"
                      f"<changefreq>{f}</changefreq></url>" for u, f in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{itens}\n</urlset>\n")


def robots(cfg: dict) -> str:
    return f"User-agent: *\nAllow: /\nSitemap: {_base(cfg)}/sitemap.xml\n"


# ----- tudo junto -----
def gerar(pasta: Path, cfg: dict | None = None, eventos: list[dict] | None = None) -> list[Path]:
    """Grava as páginas em `pasta` (o dist do site). Devolve os ficheiros principais."""
    cfg = cfg or _config()
    if not cfg.get("url_site"):
        print("seo: sem url_site no config.json, nada a fazer")
        return []
    copiar_imagens = eventos is None  # só no deploy a sério (nos testes não há rede)
    if eventos is None:
        seg = _segredos()
        try:
            eventos = buscar_eventos(seg.get("supabase_url", ""), seg.get("supabase_anon_key", ""),
                                     int(cfg.get("dias_agenda", 30)))
        except Exception as erro:  # sem rede ou sem chaves: o site publica-se na mesma
            print(f"seo: não foi possível ler os eventos ({erro})")
            eventos = []
    feitos = []
    index = pasta / "index.html"
    if index.exists():
        base_html = index.read_text(encoding="utf-8")
        novo = preparar_index(base_html, cfg)
        index.write_text(novo, encoding="utf-8")
        (pasta / "404.html").write_text(novo, encoding="utf-8")
        feitos.append(index)
        (pasta / "evento").mkdir(exist_ok=True)
        for ev in eventos:
            (pasta / "evento" / f"{int(ev['id'])}.html").write_text(
                pagina_evento(base_html, ev, cfg), encoding="utf-8")
    hoje = datetime.now(LISBOA).date().isoformat()
    for nome, conteudo in [("agenda.html", pagina_agenda(eventos, cfg)),
                           ("sitemap.xml", sitemap(cfg, eventos, hoje)),
                           ("robots.txt", robots(cfg))]:
        (pasta / nome).write_text(conteudo, encoding="utf-8")
        feitos.append(pasta / nome)
    print(f"seo: {len(eventos)} eventos, {len(eventos)} páginas em evento/")
    try:  # cópias das imagens no nosso domínio (no browser, as originais são bloqueadas)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import imagens

        if copiar_imagens:
            imagens.guardar(pasta, eventos)
    except Exception as erro:
        print(f"imagens: falhou ({erro})")
    return feitos


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python scripts/seo.py dist")
        sys.exit(1)
    gerar(Path(sys.argv[1]))
