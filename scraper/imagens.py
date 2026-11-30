"""Imagens em falta: vai à página de cada evento buscar a imagem do evento.

Muitas fontes listam eventos sem imagem (a lista da agenda da Câmara, as tarefas
agendadas do Claude...), mas a página do evento quase sempre a tem. Por ordem:
1. regras por site, quando a imagem se deduz do próprio link (ex.: Ticketline);
2. a imagem de partilha da página (og:image / twitter:image);
3. um cartaz na página (imagem com "poster"/"cartaz" no endereço, ex.: Magazine HD);
4. a primeira imagem do conteúdo principal (ex.: Fundação Bissaya Barreto, cuja
   og:image é o logótipo, igual em todas as páginas).

Corre no fim de cada execução do scraper, sobre TODOS os eventos atuais sem
imagem (os antigos e os acabados de gravar), sem usar o Claude. Cuidados:
- links partilhados por vários eventos só se abrem se forem a página de um ciclo ou
  festival (ex.: /programacao/tartufo-de-moliere/); listagens (/pt/, /agenda/) não;
- uma imagem que apareça em várias páginas diferentes é um logótipo: passa-se à
  seguinte candidata dessa página;
- respeita o robots.txt (fetch.obter_pagina) e faz uma pausa entre pedidos.
Os que ficarem sem imagem mostram o ícone/imagem da categoria na app.
"""

import re
import time
from collections import Counter
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from scraper import fetch

MAX_PAGINAS = 150  # por execução
PAUSA = 0.5  # segundos entre páginas
REPETICOES_GENERICA = 3  # mesma imagem em 3+ páginas diferentes = logótipo
_PALAVRAS_GENERICAS = ("logo", "favicon", "default", "placeholder", "share-image", "og-image",
                       "icon", "avatar", "sprite", "banner-site")
_ETIQUETAS = (("property", "og:image"), ("property", "og:image:secure_url"),
              ("name", "twitter:image"), ("property", "twitter:image"))
_EXTENSOES = (".jpg", ".jpeg", ".png", ".webp")


# ---------------------------------------------------------------------------
# 1. Regras por site: a imagem deduz-se do link, sem abrir a página
# ---------------------------------------------------------------------------
def imagem_pelo_link(url: str) -> str | None:
    partes = urlparse(url or "")
    dominio = partes.netloc.lower()
    if dominio.endswith("ticketline.pt"):
        # .../evento/pedro-abrunhosa-103581 -> cartaz oficial do espetáculo 103581
        achado = re.search(r"-(\d+)/?$", partes.path)
        if achado:
            return f"https://info.ticketline.pt/images/Espectaculos/{achado.group(1)}/cartaz.jpg"
    return None


# ---------------------------------------------------------------------------
# 2-4. Candidatas lidas da página
# ---------------------------------------------------------------------------
def _boa(endereco: str) -> bool:
    caminho = urlparse(endereco).path.lower()
    nome = caminho.rsplit("/", 1)[-1]
    return (urlparse(endereco).scheme in ("http", "https")
            and not any(p in nome for p in _PALAVRAS_GENERICAS)
            and not caminho.endswith((".svg", ".gif")))


def _src(img) -> str:
    for atributo in ("src", "data-src", "data-lazy-src"):
        valor = (img.get(atributo) or "").strip()
        if valor and not valor.startswith("data:"):
            return valor
    return ""


def candidatas_da_pagina(html: str, url: str) -> list[str]:
    """Imagens possíveis da página, da mais para a menos provável (sem repetidas)."""
    sopa = BeautifulSoup(html, "html.parser")
    achadas: list[str] = []
    for atributo, valor in _ETIQUETAS:  # 2. imagem de partilha
        meta = sopa.find("meta", attrs={atributo: valor})
        if meta and (meta.get("content") or "").strip():
            achadas.append(urljoin(url, meta["content"].strip()))
    imagens = [urljoin(url, _src(img)) for img in sopa.find_all("img") if _src(img)]
    achadas += [i for i in imagens if re.search(r"poster|cartaz", i, re.I)]  # 3. cartaz
    conteudo = sopa.find("main") or sopa.find("article") or sopa.find(
        class_=re.compile(r"entry-content|content|evento|event", re.I))
    if conteudo:  # 4. primeira imagem "a sério" do conteúdo principal
        achadas += [urljoin(url, _src(img)) for img in conteudo.find_all("img")
                    if _src(img) and urlparse(urljoin(url, _src(img))).path.lower()
                    .endswith(_EXTENSOES)][:3]
    vistas: list[str] = []
    for endereco in achadas:
        if _boa(endereco) and endereco not in vistas:
            vistas.append(endereco)
    return vistas


def imagem_da_pagina(html: str, url: str) -> str | None:
    """A melhor candidata (sem contar com repetições entre páginas)."""
    candidatas = candidatas_da_pagina(html, url)
    return candidatas[0] if candidatas else None


def _pagina_do_evento(url: str) -> bool:
    caminho = urlparse(url or "").path.strip("/")
    return (bool(url) and url.startswith(("http://", "https://")) and bool(caminho)
            and not caminho.lower().endswith(".pdf"))


def _pagina_propria(url: str) -> bool:
    """Página de um evento ou de um ciclo/festival (ex.: /programacao/tartufo-de-moliere/,
    /event/okythtx6z067hvs8, /2026/11/festival-c8-leva-oito-dias...), e não uma listagem
    (/pt/, /agenda/). Uma página destas pode ser partilhada por várias sessões do mesmo
    ciclo: a imagem do ciclo serve a todas."""
    partes = [p for p in urlparse(url or "").path.split("/") if p]
    return len(partes) >= 2 and len(partes[-1]) >= 12


def procurar(eventos: list[dict], obter, pausa: float = PAUSA,
             maximo: int = MAX_PAGINAS, existe=None) -> dict[int, str]:
    """{id do evento: imagem} para os eventos (id, url) em que se encontre uma.
    `existe(url_imagem) -> bool` confirma as imagens deduzidas do link (regras por site)."""
    por_url = Counter(ev.get("url") for ev in eventos)
    urls = [u for u, n in por_url.items() if _pagina_do_evento(u)
            and (n < REPETICOES_GENERICA or _pagina_propria(u))]  # senão é uma listagem
    candidatas_de: dict[str, list[str]] = {}
    abertas = 0
    for url in urls:
        pelo_link = imagem_pelo_link(url)
        if pelo_link and (existe is None or existe(pelo_link)):
            candidatas_de[url] = [pelo_link]
            continue
        if abertas >= maximo:
            continue
        if abertas and pausa:
            time.sleep(pausa)
        abertas += 1
        try:
            candidatas_de[url] = candidatas_da_pagina(obter(url), url)
        except Exception as erro:  # uma página que falha não pára as outras
            print(f"  imagem — não consegui abrir {url}: {erro}")
    usos = Counter(c for lista in candidatas_de.values() for c in set(lista))
    escolhida = {}
    for url, lista in candidatas_de.items():
        boa = next((c for c in lista if usos[c] < REPETICOES_GENERICA), None)
        if boa:
            escolhida[url] = boa
    return {int(ev["id"]): escolhida[ev["url"]] for ev in eventos if ev.get("url") in escolhida}


def _existe(cliente_http):
    def verificar(url: str) -> bool:
        try:
            resposta = cliente_http.get(url)
            tipo = resposta.headers.get("content-type", "")
            return resposta.status_code == 200 and tipo.startswith("image/")
        except Exception:
            return False
    return verificar


def preencher_em_falta(armazem, cliente_http, pausa: float = PAUSA) -> int:
    """Procura e grava as imagens que faltam. Devolve quantas foram gravadas."""
    eventos = armazem.eventos_sem_imagem()
    encontradas = procurar(eventos, lambda url: fetch.obter_pagina(url, cliente_http), pausa,
                           existe=_existe(cliente_http))
    for id_evento, imagem in encontradas.items():
        armazem.definir_imagem(id_evento, imagem)
    print(f"[imagens] {len(eventos)} eventos sem imagem, {len(encontradas)} preenchidos")
    return len(encontradas)
