"""Imagens em falta: vai à página de cada evento buscar a imagem oficial (og:image).

Muitas fontes listam eventos sem imagem (a lista da agenda da Câmara, as tarefas
agendadas do Claude...), mas a página do evento quase sempre tem a imagem de
partilha que o organizador escolheu (a mesma que aparece no WhatsApp/Facebook).

Corre no fim de cada execução do scraper, sobre TODOS os eventos atuais sem
imagem (os antigos e os acabados de gravar), sem usar o Claude. Cuidados:
- links partilhados por vários eventos são páginas de listagem: não se abrem;
- uma imagem que apareça em vários eventos diferentes é o logótipo do site: ignora-se;
- respeita o robots.txt (fetch.obter_pagina) e faz uma pausa entre pedidos.
Os que ficarem sem imagem mostram a imagem da categoria na app.
"""

import time
from collections import Counter
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from scraper import fetch

MAX_PAGINAS = 150  # por execução
PAUSA = 0.5  # segundos entre páginas
REPETICOES_GENERICA = 3  # mesma imagem em 3+ páginas diferentes = logótipo
_PALAVRAS_GENERICAS = ("logo", "favicon", "default", "placeholder", "share-image", "og-image")
_ETIQUETAS = (("property", "og:image"), ("property", "og:image:secure_url"),
              ("name", "twitter:image"), ("property", "twitter:image"))


def imagem_da_pagina(html: str, url: str) -> str | None:
    """A imagem de partilha da página (og:image ou twitter:image), em URL absoluto."""
    sopa = BeautifulSoup(html, "html.parser")
    for atributo, valor in _ETIQUETAS:
        meta = sopa.find("meta", attrs={atributo: valor})
        conteudo = (meta.get("content") or "").strip() if meta else ""
        if not conteudo:
            continue
        absoluto = urljoin(url, conteudo)
        if urlparse(absoluto).scheme not in ("http", "https"):
            continue
        nome = urlparse(absoluto).path.rsplit("/", 1)[-1].lower()
        if any(p in nome for p in _PALAVRAS_GENERICAS):
            return None
        return absoluto
    return None


def _pagina_do_evento(url: str) -> bool:
    caminho = urlparse(url or "").path.strip("/")
    return bool(url) and url.startswith(("http://", "https://")) and bool(caminho)


def procurar(eventos: list[dict], obter, pausa: float = PAUSA,
             maximo: int = MAX_PAGINAS) -> dict[int, str]:
    """{id do evento: imagem} para os eventos (id, url) que a tiverem na página."""
    por_url = Counter(ev.get("url") for ev in eventos)
    urls = [u for u, n in por_url.items() if _pagina_do_evento(u)
            and n < REPETICOES_GENERICA]  # link partilhado por muitos = listagem
    imagem_de: dict[str, str] = {}
    for i, url in enumerate(urls[:maximo]):
        if i and pausa:
            time.sleep(pausa)
        try:
            imagem = imagem_da_pagina(obter(url), url)
        except Exception as erro:  # uma página que falha não pára as outras
            print(f"  imagem — não consegui abrir {url}: {erro}")
            continue
        if imagem:
            imagem_de[url] = imagem
    usos = Counter(imagem_de.values())
    return {int(ev["id"]): imagem_de[ev["url"]] for ev in eventos
            if ev.get("url") in imagem_de
            and usos[imagem_de[ev["url"]]] < REPETICOES_GENERICA}


def preencher_em_falta(armazem, cliente_http, pausa: float = PAUSA) -> int:
    """Procura e grava as imagens que faltam. Devolve quantas foram gravadas."""
    eventos = armazem.eventos_sem_imagem()
    encontradas = procurar(eventos, lambda url: fetch.obter_pagina(url, cliente_http), pausa)
    for id_evento, imagem in encontradas.items():
        armazem.definir_imagem(id_evento, imagem)
    print(f"[imagens] {len(eventos)} eventos sem imagem, {len(encontradas)} preenchidos")
    return len(encontradas)
