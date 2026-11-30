"""Cópias das imagens dos eventos no próprio site (myowncity.net/imagens/<id>.jpg).

Porquê: no browser, a app (Flutter) só consegue desenhar imagens de outros sites se
esses sites o autorizarem (cabeçalhos CORS). A maioria das fontes (TAGV, UC,
Convento...) não autoriza, por isso as imagens não apareciam no site. As cópias
ficam no nosso domínio (o GitHub Pages autoriza tudo) e vêm reduzidas a 900 px,
o que também as torna mais rápidas no telemóvel.

Corre no deploy do site (seo.gerar). Uma imagem que falhe não impede nada: a app
tenta a original e, se também falhar, mostra o ícone da categoria.
"""

import io
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PASTA = "imagens"
LARGURA = 900
MAXIMO_BYTES = 8 * 1024 * 1024
CABECALHOS = {"User-Agent": "Mozilla/5.0 (compatible; MyOwnCity/1.0; +https://myowncity.net)"}


def descarregar(url: str, abrir=urllib.request.urlopen) -> bytes | None:
    if not url.startswith(("https://", "http://")):
        return None
    try:
        with abrir(urllib.request.Request(url, headers=CABECALHOS), timeout=15) as resposta:
            tipo = resposta.headers.get("Content-Type", "") if resposta.headers else ""
            if tipo and not tipo.startswith("image/"):
                return None
            dados = resposta.read(MAXIMO_BYTES + 1)
    except Exception:
        return None
    return dados if dados and len(dados) <= MAXIMO_BYTES else None


def reduzir(dados: bytes, largura: int = LARGURA) -> bytes | None:
    """JPEG com no máximo `largura` px de largura. None se não for uma imagem."""
    try:
        from PIL import Image
    except ImportError:  # sem Pillow: guarda tal como veio
        return dados
    try:
        imagem = Image.open(io.BytesIO(dados))
        imagem.thumbnail((largura, largura * 3))
        saida = io.BytesIO()
        imagem.convert("RGB").save(saida, "JPEG", quality=80, optimize=True, progressive=True)
        return saida.getvalue()
    except Exception:
        return None


def guardar(pasta: Path, eventos: list[dict], abrir=urllib.request.urlopen) -> int:
    """Grava pasta/imagens/<id>.jpg para cada evento com imagem. Devolve quantas."""
    destino = pasta / PASTA
    destino.mkdir(parents=True, exist_ok=True)
    com_imagem = [ev for ev in eventos if ev.get("imagem") and ev.get("id") is not None]

    def tratar(ev: dict) -> bool:
        dados = descarregar(ev["imagem"], abrir)
        jpeg = reduzir(dados) if dados else None
        if not jpeg:
            return False
        (destino / f"{int(ev['id'])}.jpg").write_bytes(jpeg)
        return True

    with ThreadPoolExecutor(max_workers=8) as grupo:
        feitas = sum(grupo.map(tratar, com_imagem))
    print(f"imagens: {feitas} de {len(com_imagem)} copiadas para {PASTA}/")
    return feitas
