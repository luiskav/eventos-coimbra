import httpx

from scraper import fetch

AGENDA = """<html><body>
<a href="/Comprar/Bilhetes/190275-stone_dead-salao_brazil_jacc/">Stone Dead</a>
<a href="/Comprar/Bilhetes/190275-stone_dead-salao_brazil_jacc/">Mais Info</a>
<a href="/Comprar/Bilhetes/190275-stone_dead-salao_brazil_jacc/Lotacao">Comprar</a>
<a href="https://salaobrazil.bol.pt/Comprar/Bilhetes/190881-sessa-salao_brazil_jacc/">Sessa</a>
<a href="/Ajuda/ComoComprar">Ajuda</a>
</body></html>"""

EVENTO = """<html><head>
<meta property="og:image" content="https://img.bol.pt/cartaz163717_grande.png"></head>
<body><h1>Stone Dead</h1><p>Sessão</p><p>12 dez 2026 22:00</p><p>Preços - Geral - 8€</p>
</body></html>"""


def test_links_de_eventos_sem_repetidos_nem_compra():
    links = fetch.links_de_eventos(AGENDA, "https://salaobrazil.bol.pt/", "/Comprar/Bilhetes/")
    assert links == [
        "https://salaobrazil.bol.pt/Comprar/Bilhetes/190275-stone_dead-salao_brazil_jacc/",
        "https://salaobrazil.bol.pt/Comprar/Bilhetes/190881-sessa-salao_brazil_jacc/"]
    assert len(fetch.links_de_eventos(AGENDA, "https://salaobrazil.bol.pt/",
                                      "/Comprar/Bilhetes/", maximo=1)) == 1


def test_textos_dos_eventos_abre_cada_pagina_e_continua_apos_erro():
    def responder(pedido):
        if pedido.url.path == "/robots.txt":
            return httpx.Response(404)
        if "190881" in pedido.url.path:
            return httpx.Response(500)
        return httpx.Response(200, text=EVENTO)

    with fetch.novo_cliente(httpx.MockTransport(responder)) as cliente:
        texto, erros = fetch.textos_dos_eventos(AGENDA, "https://salaobrazil.bol.pt/",
                                                "/Comprar/Bilhetes/", cliente)
    assert texto.startswith("=== Evento [link: https://salaobrazil.bol.pt/Comprar/Bilhetes/"
                            "190275-stone_dead-salao_brazil_jacc/] "
                            "[imagem: https://img.bol.pt/cartaz163717_grande.png] ===")
    assert "12 dez 2026 22:00" in texto and "8€" in texto
    assert len(erros) == 1 and "190881" in erros[0]
