"""Descarregar e limpar páginas de agenda (Fase 2, tarefas 2.2 e 2.3)."""

import re
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
from weakref import WeakKeyDictionary

import httpx
from bs4 import BeautifulSoup

# O robô identifica-se e diz onde ler as regras e a quem escrever (ver docs/termos.md).
USER_AGENT = "MyOwnCityBot/1.0 (+https://myowncity.net/termos.html; info@myowncity.net)"
# ~150 000 caracteres ≈ 40 000 tokens: bem abaixo dos 100 000 tokens a partir dos quais
# o Claude Haiku 5.5 fica 5 vezes mais caro.
MAX_CARACTERES = 150_000


class ErroRecolha(Exception):
    """Falha ao descarregar ou ler uma página."""


def novo_cliente(transporte: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept-Language": "pt-PT,pt;q=0.9"},
        timeout=20,
        follow_redirects=True,
        transport=transporte,
    )


# Um robots.txt por site e por cliente: lê-se uma vez por execução, não a cada página.
_ROBOTS: "WeakKeyDictionary[httpx.Client, dict[str, RobotFileParser | bool]]" = WeakKeyDictionary()


def _regras(site: str, cliente: httpx.Client) -> RobotFileParser | bool:
    """RobotFileParser do site, ou True (tudo permitido) / False (nada permitido)."""
    try:
        resposta = cliente.get(f"{site}/robots.txt")
    except httpx.HTTPError:
        return False  # na dúvida, não visitar
    if resposta.status_code in (401, 403):
        return False
    if resposta.status_code >= 400:
        return True
    leitor = RobotFileParser()
    leitor.parse(resposta.text.splitlines())
    return leitor


def pode_visitar(url: str, cliente: httpx.Client) -> bool:
    """Respeita o robots.txt do site. Sem robots.txt (404) = permitido.

    Um site que bloqueie o MyOwnCityBot (ou todos os robôs) deixa de ser visitado na
    execução seguinte, sem mexer no código.
    """
    partes = urlparse(url)
    site = f"{partes.scheme}://{partes.netloc}"
    cache = _ROBOTS.setdefault(cliente, {})
    if site not in cache:
        cache[site] = _regras(site, cliente)
    regras = cache[site]
    if isinstance(regras, bool):
        return regras
    return regras.can_fetch(USER_AGENT, url)


def obter_pagina(url: str, cliente: httpx.Client) -> str:
    if not pode_visitar(url, cliente):
        raise ErroRecolha(f"robots.txt não permite visitar {url}")
    try:
        resposta = cliente.get(url)
        resposta.raise_for_status()
    except httpx.HTTPError as erro:
        raise ErroRecolha(f"Erro ao descarregar {url}: {erro}") from erro
    return resposta.text


def limpar_html(html: str, base_url: str, seletor: str = "",
                max_caracteres: int = MAX_CARACTERES) -> str:
    """Fica só com o texto útil, com os links e imagens em URL absoluto.

    Exemplo: <a href="/e/1">Fado</a>  ->  'Fado [link: https://site.pt/e/1]'
    """
    sopa = BeautifulSoup(html, "html.parser")
    for lixo in sopa(["script", "style", "noscript", "svg", "iframe", "form", "nav", "footer"]):
        lixo.decompose()
    for cabecalho in sopa.select("body > header"):  # só o cabeçalho do site, não o dos eventos
        cabecalho.decompose()

    zona = sopa.select_one(seletor) if seletor else None
    zona = zona or sopa.body or sopa

    for imagem in zona.find_all("img"):
        src = imagem.get("src") or imagem.get("data-src")
        if src:
            imagem.replace_with(f" [imagem: {urljoin(base_url, src)}] ")
        else:
            imagem.decompose()
    for link in zona.find_all("a"):
        href = link.get("href")
        texto = link.get_text(" ", strip=True)
        if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
            link.replace_with(f"{texto} [link: {urljoin(base_url, href)}]")
        else:
            link.replace_with(texto)

    texto = zona.get_text("\n")
    linhas = [" ".join(linha.split()) for linha in texto.splitlines()]
    texto = "\n".join(linha for linha in linhas if linha)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto[:max_caracteres]


# --- Páginas de agenda sem datas (ex.: BOL): abrir a página de cada evento -----------
MAX_LINKS = 25            # páginas de eventos abertas por fonte, no máximo
MAX_POR_EVENTO = 4000     # caracteres de cada página de evento enviados ao Claude


def links_de_eventos(html: str, base_url: str, padrao: str,
                     maximo: int = MAX_LINKS) -> list[str]:
    """Links (absolutos, sem repetir, pela ordem da página) que contêm `padrao`.

    Ex.: na BOL, padrao "/Comprar/Bilhetes/" apanha as páginas dos espetáculos e
    deixa de fora as de compra (".../Lotacao").
    """
    sopa = BeautifulSoup(html, "html.parser")
    vistos: list[str] = []
    for a in sopa.find_all("a", href=True):
        url = urljoin(base_url, a["href"]).split("#")[0]
        if padrao not in url or url.rstrip("/").lower().endswith("/lotacao"):
            continue
        if url not in vistos:
            vistos.append(url)
        if len(vistos) >= maximo:
            break
    return vistos


def imagem_og(html: str, base_url: str) -> str:
    sopa = BeautifulSoup(html, "html.parser")
    meta = sopa.find("meta", attrs={"property": "og:image"}) or \
        sopa.find("meta", attrs={"name": "og:image"})
    return urljoin(base_url, meta["content"]) if meta and meta.get("content") else ""


def textos_dos_eventos(html: str, base_url: str, padrao: str, cliente: httpx.Client,
                       seletor: str = "", maximo: int = MAX_LINKS) -> tuple[str, list[str]]:
    """Abre a página de cada evento da agenda e junta os textos (um bloco por evento).

    Devolve o texto para o Claude e os erros (uma página que falhe não pára as outras).
    """
    blocos, erros = [], []
    for url in links_de_eventos(html, base_url, padrao, maximo):
        try:
            pagina = obter_pagina(url, cliente)
        except ErroRecolha as erro:
            erros.append(str(erro))
            continue
        imagem = imagem_og(pagina, url)
        texto = limpar_html(pagina, url, seletor, MAX_POR_EVENTO)
        blocos.append(f"=== Evento [link: {url}]"
                      + (f" [imagem: {imagem}]" if imagem else "") + f" ===\n{texto}")
    return "\n\n".join(blocos), erros
