"""Testes do bloco G: cópia local dos eventos e ecrã de carregamento do site."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

from data import CacheEventos
from scripts import splash
from tests.conftest import fazer_evento
from tests.test_favoritos import ArmazenamentoFalso

FIXTURE = splash.RAIZ / "tests" / "fixtures" / "flet_index.html"


def test_cache_guarda_le_e_ignora_passados():
    armazem = ArmazenamentoFalso()
    cache = CacheEventos(armazem)
    agora = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
    futuro = fazer_evento(1, "Futuro", agora + timedelta(days=1))
    passado = fazer_evento(2, "Passado", agora - timedelta(days=2))
    asyncio.run(cache.guardar([futuro, passado]))
    lidos = asyncio.run(cache.ler(agora))
    assert [e.titulo for e in lidos] == ["Futuro"]
    assert lidos[0] == futuro  # ida e volta sem perder nada


def test_cache_estragada_ou_indisponivel():
    assert asyncio.run(CacheEventos(ArmazenamentoFalso({"eventos.cache": "{x"})).ler()) == []
    assert asyncio.run(CacheEventos(ArmazenamentoFalso(falhar=True)).ler()) == []


def test_splash_acrescenta_uma_vez():
    original = FIXTURE.read_text(encoding="utf-8")
    novo, msg = splash.aplicar(original)
    assert "acrescentado" in msg
    assert novo.count('id="ec-splash"') == 1 and "ec-roda" in novo and "ec-orbita" in novo
    assert novo.index("globalThis.jsConnect") > novo.index('src="python.js"')
    assert "#0A0A0A" in novo and "A preparar a agenda" not in novo
    assert "não se passa nada em COIMBRA?" in novo  # a 1.a frase do config, logo no HTML
    outra_vez, msg2 = splash.aplicar(novo)
    assert outra_vez == novo and "nada a fazer" in msg2


def test_splash_formato_inesperado_nao_mexe():
    html = "<html><head></head><body>sem flet</body></html>"
    novo, msg = splash.aplicar(html)
    assert novo == html and msg.startswith("AVISO")


def test_splash_main(tmp_path, capsys):
    destino = tmp_path / "index.html"
    destino.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    assert splash.main([str(destino)]) == 0
    assert "ec-splash" in destino.read_text(encoding="utf-8")
    assert (tmp_path / "404.html").read_text(encoding="utf-8") == destino.read_text(
        encoding="utf-8")  # links como /evento/123 abrem a app


def test_paginas_legais(tmp_path):
    import sys

    sys.path.insert(0, str(splash.RAIZ / "scripts"))
    import paginas_legais

    cfg = {"nome": "Eventos Teste", "cidade": "Coimbra", "contacto": "ola@exemplo.pt",
           "responsavel": "Empresa X", "data_textos_legais": "2026-11-22"}
    feitos = paginas_legais.gerar(tmp_path, cfg)
    assert [f.name for f in feitos] == ["privacidade.html", "termos.html", "privacy.html",
                                        "terms.html"]
    privacy = feitos[2].read_text(encoding="utf-8")
    assert '<html lang="en">' in privacy and "<h1>Privacy policy</h1>" in privacy
    assert 'href="privacidade.html"' in privacy and "{" not in privacy.split("</style>")[1]
    privacidade = feitos[0].read_text(encoding="utf-8")
    assert "<h1>Política de privacidade</h1>" in privacidade and "Empresa X" in privacidade
    assert 'href="mailto:ola@exemplo.pt"' in privacidade and "{" not in privacidade.split(
        "</style>")[1]
    assert "<ul><li>" in privacidade
    # o splash.py também gera as páginas, ao lado do index.html
    destino = tmp_path / "site"
    destino.mkdir()
    (destino / "index.html").write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    splash.main([str(destino / "index.html")])
    assert (destino / "termos.html").exists()


def test_cname_do_dominio_proprio(tmp_path):
    destino = splash.escrever_cname(tmp_path)
    assert destino is not None and destino.read_text(encoding="utf-8").strip() == "myowncity.net"


def test_splash_copia_assets(tmp_path):
    destino = tmp_path / "index.html"
    destino.write_text((Path(__file__).parent / "fixtures" / "flet_index.html")
                       .read_text(encoding="utf-8"), encoding="utf-8")
    splash.main([str(destino)])
    assert (tmp_path / "favicon.png").read_bytes() == (
        splash.RAIZ / "src" / "assets" / "favicon.png").read_bytes()
    assert (tmp_path / "icons" / "icon-192.png").exists()
