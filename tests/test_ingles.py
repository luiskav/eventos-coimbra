"""Versão em inglês da interface (os eventos ficam na língua original)."""

import asyncio
from dataclasses import replace
from datetime import UTC, date, datetime

import flet as ft

import agenda
import i18n
from tests.conftest import fazer_evento
from tests.test_favoritos import ArmazenamentoFalso
from tests.test_views import criar_app, textos
from views import ecra_evento, ecra_sobre

HOJE = date(2026, 11, 29)


def test_todas_as_chaves_existem_nas_duas_linguas():
    assert set(i18n.TEXTOS["pt"]) == set(i18n.TEXTOS["en"])


def test_lingua_do_dispositivo():
    assert i18n.a_partir_do_dispositivo(["pt-PT"]) == "pt"
    assert i18n.a_partir_do_dispositivo(["pt_BR", "en"]) == "pt"
    assert i18n.a_partir_do_dispositivo(["it-IT"]) == "en"
    assert i18n.a_partir_do_dispositivo(["", None, "en-GB"]) == "en"
    assert i18n.a_partir_do_dispositivo([]) == "pt"


def test_datas_em_ingles():
    i18n.definir("en")
    assert agenda.formatar_dia(HOJE, HOJE) == "Today"
    assert agenda.formatar_dia(date(2026, 12, 5), HOJE) == "Saturday, 5 December"
    assert agenda.formatar_intervalo(date(2026, 12, 5), date(2026, 12, 8)) == "5–8 December"
    assert agenda.formatar_intervalo(date(2026, 12, 30), date(2027, 1, 2)) == "30 Dec – 2 Jan"
    colecao = fazer_evento(inicio=datetime(2001, 1, 15, tzinfo=UTC),
                           fim=datetime(2026, 12, 31, 23, 59, tzinfo=UTC))
    assert agenda.quando(colecao, HOJE) == "On until 31 December"
    assert agenda.resumo(colecao, HOJE).startswith("On now · until 31/12")
    assert list(agenda.periodos().values()) == ["Today", "Tomorrow", "Weekend", "All"]


def test_datas_em_portugues_continuam_iguais():
    assert agenda.formatar_dia(date(2026, 12, 5), HOJE) == "Sábado, 5 de dezembro"
    assert agenda.formatar_intervalo(date(2026, 12, 5), date(2026, 12, 8)) == (
        "De 5 a 8 de dezembro")


def test_partilha_e_reportar_em_ingles(evento):
    i18n.definir("en")
    assert "Found on My Own City" in agenda.texto_partilha(evento, "My Own City", "https://x.pt")
    assert "Error%20in%20event" in agenda.url_reportar_erro(evento, "a@b.pt")


def test_config_categorias_e_textos(config):
    cfg = replace(config, categorias_en={"musica": "Music"}, slogan="Tudo", slogan_en="All",
                  url_site="https://x.pt/")
    assert cfg.rotulo_categoria("musica") == "Música" and cfg.texto("slogan") == "Tudo"
    i18n.definir("en")
    assert list(cfg.categorias_idioma().values()) == ["Music", "Teatro", "Outros"]
    assert cfg.texto("slogan") == "All" and cfg.texto("texto_sobre") == ""
    assert cfg.url_pagina_idioma("privacidade") == "https://x.pt/privacy.html"


def test_seletor_muda_a_lingua_e_guarda(config, eventos):
    app, pagina = criar_app(config, eventos)
    ecra = app.ecra_agenda
    ecra.texto, ecra.periodo = "fado", "fim_de_semana"
    assert ["PT", "EN"] == [c.content.controls[0].value for c in ecra.seletor_lingua.controls]
    app.pedir_idioma("en")
    assert i18n.idioma() == "en"
    assert asyncio.run(app.armazenamento.get(i18n.CHAVE_PREFERENCIA)) == "en"
    novo = app.ecra_agenda
    assert novo is not ecra and novo.texto == "fado" and novo.periodo == "fim_de_semana"
    assert "This weekend" in textos(novo.cabecalho)
    assert novo.pesquisa.hint_text == "Search events or venues"
    assert pagina.locale_configuration.current_locale.language_code == "en"
    barra = pagina.views[0].bottom_appbar
    assert [item.content.controls[1].value for item in barra.content.controls] == \
        ["Events", "My events", "My spots", "About"]


def test_arranque_usa_a_lingua_guardada(config, eventos):
    from data import FonteDados
    from tests.test_views import AppTeste, PaginaFalsa

    armazenamento = ArmazenamentoFalso()
    asyncio.run(armazenamento.set(i18n.CHAVE_PREFERENCIA, "en"))
    app = AppTeste(PaginaFalsa(), config=config,
                   dados=FonteDados(config, http_get=lambda u, c: []),
                   armazenamento=armazenamento)
    asyncio.run(app.iniciar())
    assert i18n.idioma() == "en"


def test_detalhe_e_sobre_em_ingles(config, eventos):
    app, _ = criar_app(replace(config, contacto="a@b.pt", url_site="https://x.pt/"), eventos)
    i18n.definir("en")
    detalhe = " ".join(textos(ecra_evento.construir(app, eventos[0]).controls[0]))
    assert "Event website" in detalhe and "Report an error" in detalhe
    assert eventos[0].titulo in detalhe  # o evento fica na língua original
    sobre = ecra_sobre.construir(app)
    urls = []

    def visitar(c):
        if getattr(c, "url", None):
            urls.append(c.url)
        for nome in ("content", "controls"):
            filho = getattr(c, nome, None)
            for f in filho if isinstance(filho, list) else [filho] if filho else []:
                visitar(f)

    visitar(sobre)
    assert "https://x.pt/terms.html" in urls
    assert "Share the app" in textos(sobre)
    assert isinstance(sobre, ft.Container)
