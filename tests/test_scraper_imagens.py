"""Imagens em falta: og:image da página de cada evento (scraper/imagens.py)."""
import json

import httpx

from scraper import imagens
from scraper.store import Armazem


def _html(imagem: str, propriedade="og:image") -> str:
    return f'<html><head><meta property="{propriedade}" content="{imagem}"></head></html>'


def test_le_og_image_e_torna_absoluto():
    assert imagens.imagem_da_pagina(_html("/fotos/cartaz.jpg"), "https://tagv.pt/agenda/x/") \
        == "https://tagv.pt/fotos/cartaz.jpg"
    html = '<meta name="twitter:image" content="https://a.pt/b.jpg">'
    assert imagens.imagem_da_pagina(html, "https://a.pt/e") == "https://a.pt/b.jpg"


def test_ignora_logotipos_e_paginas_sem_imagem():
    assert imagens.imagem_da_pagina(_html("https://a.pt/img/logo-site.png"), "https://a.pt/e") \
        is None
    assert imagens.imagem_da_pagina("<html></html>", "https://a.pt/e") is None


def test_procurar_salta_listagens_e_imagens_genericas():
    eventos = [
        {"id": 1, "url": "https://tagv.pt/agenda/luana/"},
        {"id": 2, "url": "https://tagv.pt/agenda/luana/"},       # 2 sessões: ok
        {"id": 3, "url": "https://camara.pt/agenda"},             # listagem (3+ eventos)
        {"id": 4, "url": "https://camara.pt/agenda"},
        {"id": 5, "url": "https://camara.pt/agenda"},
        {"id": 6, "url": "https://x.pt/e/1"}, {"id": 7, "url": "https://x.pt/e/2"},
        {"id": 8, "url": "https://x.pt/e/3"},                     # mesma imagem: genérica
        {"id": 9, "url": "https://falha.pt/e"},
        {"id": 10, "url": "https://site.pt/"},                    # página inicial
    ]
    abertas = []

    def obter(url):
        abertas.append(url)
        if "falha" in url:
            raise OSError("sem rede")
        if "x.pt" in url:
            return _html("https://x.pt/capa.jpg")
        return _html(f"{url}cartaz.jpg")

    achadas = imagens.procurar(eventos, obter, pausa=0)
    assert achadas == {1: "https://tagv.pt/agenda/luana/cartaz.jpg",
                       2: "https://tagv.pt/agenda/luana/cartaz.jpg"}
    assert "https://camara.pt/agenda" not in abertas and "https://site.pt/" not in abertas


def test_armazem_le_sem_imagem_e_so_grava_se_continuar_vazio():
    pedidos = []

    def responder(pedido: httpx.Request):
        pedidos.append(pedido)
        if pedido.method == "GET":
            return httpx.Response(200, json=[{"id": 1, "url": "https://a.pt/e"},
                                             {"id": 2, "url": None}])
        return httpx.Response(204)

    armazem = Armazem("https://x.supabase.co", "chave", httpx.MockTransport(responder))
    assert armazem.eventos_sem_imagem() == [{"id": 1, "url": "https://a.pt/e"}]
    assert pedidos[0].url.params["imagem"] == "is.null"
    armazem.definir_imagem(1, "https://a.pt/c.jpg")
    patch = pedidos[1]
    assert patch.method == "PATCH" and patch.url.params["id"] == "eq.1"
    assert patch.url.params["imagem"] == "is.null"
    assert json.loads(patch.content) == {"imagem": "https://a.pt/c.jpg"}


def test_fonte_imagens_so_preenche_as_imagens(monkeypatch):
    from scraper import run, store

    chamadas = []
    monkeypatch.setattr(store, "Armazem", lambda url, chave: "armazem")
    monkeypatch.setattr(imagens, "preencher_em_falta",
                        lambda armazem, cliente: chamadas.append(armazem) or 0)
    assert run.main(["--fonte", "imagens"]) == 0
    assert chamadas == ["armazem"]
