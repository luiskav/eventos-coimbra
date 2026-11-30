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


def test_ticketline_deduz_o_cartaz_pelo_link():
    url = "http://www.ticketline.pt/evento/pedro-abrunhosa-103581"
    assert imagens.imagem_pelo_link(url) == \
        "https://info.ticketline.pt/images/Espectaculos/103581/cartaz.jpg"
    achadas = imagens.procurar([{"id": 1, "url": url}], lambda u: 1 / 0, pausa=0,
                               existe=lambda u: True)
    assert achadas[1].endswith("/103581/cartaz.jpg")
    assert imagens.procurar([{"id": 1, "url": url}], lambda u: "", pausa=0,
                            existe=lambda u: False) == {}


def test_cartaz_sem_og_image_magazine_hd():
    html = ('<html><body><img src="/img/logo.png">'
            '<img src="/filme/images/posters/verity.jpg"></body></html>')
    assert imagens.imagem_da_pagina(html, "https://www.magazine-hd.com/filme/verity") == \
        "https://www.magazine-hd.com/filme/images/posters/verity.jpg"


def test_og_generica_passa_para_a_imagem_do_conteudo_fbb():
    def pagina(n):
        return ('<html><head><meta property="og:image" '
                'content="https://agenda.fbb.pt/wp-content/uploads/2019/05/fbb-34.jpg"></head>'
                f'<body><main><img src="/wp-content/uploads/2026/11/evento-{n}.jpg">'
                '</main></body></html>')

    eventos = [{"id": n, "url": f"https://agenda.fbb.pt/eventos/e{n}/"} for n in (1, 2, 3)]
    achadas = imagens.procurar(eventos, lambda u: pagina(u[-2]), pausa=0)
    assert achadas == {n: f"https://agenda.fbb.pt/wp-content/uploads/2026/11/evento-{n}.jpg"
                       for n in (1, 2, 3)}


def test_nao_abre_pdfs():
    abertas = []
    imagens.procurar([{"id": 1, "url": "https://www.coimbra.pt/x/Programacao_Natal.pdf"}],
                     lambda u: abertas.append(u) or "", pausa=0)
    assert abertas == []


def test_gravar_sem_imagem_nao_apaga_a_imagem_ja_encontrada():
    from datetime import UTC, datetime

    from scraper.models import validar_eventos

    pedidos = []

    def responder(pedido: httpx.Request):
        pedidos.append(pedido)
        if pedido.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(201)

    armazem = Armazem("https://p.supabase.co", "k", httpx.MockTransport(responder))
    eventos, _ = validar_eventos(
        [{"titulo": "Com", "inicio": "2026-12-05T21:30:00", "local": "Sala",
          "url": "https://x/1", "imagem": "https://x/c.jpg"},
         {"titulo": "Sem", "inicio": "2026-12-06T21:00:00", "local": "Sala",
          "url": "https://x/2"}],
        "", datetime(2026, 11, 30, tzinfo=UTC))
    armazem.gravar_eventos(1, eventos)
    lotes = [json.loads(p.content) for p in pedidos if p.method == "POST"]
    assert len(lotes) == 2
    assert lotes[0][0]["imagem"] == "https://x/c.jpg"
    assert "imagem" not in lotes[1][0]  # não manda imagem=null por cima da que existe


def test_pagina_de_ciclo_partilhada_abre_listagem_nao():
    eventos = [{"id": n, "url": "https://oteatrao.com/programacao/tartufo-de-moliere/"}
               for n in (1, 2, 3)]
    eventos += [{"id": n, "url": "https://coimbraconvento.pt/pt/"} for n in (4, 5, 6)]
    abertas = []

    def obter(url):
        abertas.append(url)
        return _html("https://oteatrao.com/wp-content/uploads/tartufo.jpg")

    achadas = imagens.procurar(eventos, obter, pausa=0)
    assert set(achadas) == {1, 2, 3}
    assert abertas == ["https://oteatrao.com/programacao/tartufo-de-moliere/"]
