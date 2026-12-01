"""Pesquisa: procura em toda a agenda (não só no dia de hoje), por ordem cronológica."""
from datetime import UTC, datetime

import agenda
from tests.conftest import fazer_evento
from tests.test_views import criar_app, textos

AGORA = datetime(2026, 11, 16, 9, 0)


def _eventos():
    return [
        fazer_evento(1, "Fado no Largo", datetime(2027, 3, 10, 21, 0, tzinfo=UTC),
                     local="TAGV"),
        fazer_evento(2, "Noite de Fado", datetime(2026, 12, 5, 22, 0, tzinfo=UTC)),
        fazer_evento(3, "Jazz hoje", datetime(2026, 11, 16, 21, 0, tzinfo=UTC)),
        fazer_evento(4, "Fado antigo", datetime(2026, 10, 1, 21, 0, tzinfo=UTC)),  # já passou
    ]


def test_filtrar_tudo_encontra_meses_depois_por_ordem():
    achados = agenda.filtrar(_eventos(), periodo="tudo", texto="fado", agora=AGORA)
    assert [e.id for e in achados] == [2, 1]  # cronológico e sem o que já passou


def test_varias_palavras_em_campos_diferentes():
    achados = agenda.filtrar(_eventos(), periodo="tudo", texto="fado tagv", agora=AGORA)
    assert [e.id for e in achados] == [1]


def test_ecra_pesquisa_em_toda_a_agenda_e_volta_ao_periodo(config):
    app, _ = criar_app(config, _eventos())
    ecra = app.ecra_agenda
    assert ecra.periodo == "hoje"
    ecra.pesquisar("fado")
    t = textos(ecra.lista)
    assert ecra.periodo == "tudo" and "Resultados para «fado»" in t
    assert t.index("Noite de Fado") < t.index("Fado no Largo")
    assert "Jazz hoje" not in t
    ecra.pesquisar("")
    assert ecra.periodo == "hoje" and "Jazz hoje" in textos(ecra.lista)


def test_escolher_periodo_durante_a_pesquisa_limita(config):
    app, _ = criar_app(config, _eventos())
    ecra = app.ecra_agenda
    ecra.pesquisar("fado")
    ecra._escolher_periodo("30_dias")
    t = textos(ecra.lista)
    assert "Noite de Fado" in t and "Fado no Largo" not in t
    ecra.pesquisar("")  # apagar o texto mantém o período escolhido
    assert ecra.periodo == "30_dias"


def test_pesquisa_ignora_categoria_e_gratis_e_repoe_depois(config):
    app, _ = criar_app(config, _eventos())
    ecra = app.ecra_agenda
    ecra._escolher_categoria("desporto")
    ecra.pesquisar("fado")
    assert not ecra.categorias and "Noite de Fado" in textos(ecra.lista)
    ecra.pesquisar("")
    assert ecra.categorias == {"desporto"} and ecra.periodo == "hoje"


def test_filtro_escolhido_durante_a_pesquisa_fica(config):
    app, _ = criar_app(config, _eventos())
    ecra = app.ecra_agenda
    ecra.pesquisar("fado")
    ecra._escolher_categoria("musica")
    ecra.pesquisar("")
    assert ecra.categorias == {"musica"} and ecra.periodo == "tudo"


def test_tudo_poe_o_que_ja_decorre_no_fim(config):
    expo = fazer_evento(9, "Expo longa", datetime(2026, 10, 1, 10, 0, tzinfo=UTC),
                        fim=datetime(2027, 1, 31, 18, 0, tzinfo=UTC), categoria="exposicao")
    app, _ = criar_app(config, _eventos() + [expo])
    ecra = app.ecra_agenda
    ecra._escolher_periodo("tudo")
    t = textos(ecra.lista)
    assert "Tudo o que vem aí" in t
    assert t.index("Jazz hoje") < t.index("Noite de Fado") < t.index("Fado no Largo")
    assert t.index("Fado no Largo") < t.index("A decorrer") < t.index("Expo longa")


def test_sem_resultados_mostra_limpar_filtros(config):
    app, _ = criar_app(config, _eventos())
    ecra = app.ecra_agenda
    ecra._escolher_categoria("desporto")
    assert "Limpar filtros" in textos(ecra.lista)
    ecra.limpar_filtros()
    assert not ecra.categorias and ecra.periodo == "tudo"
    assert "Fado no Largo" in textos(ecra.lista)


def test_cruz_apaga_a_pesquisa_toda_e_repoe_os_filtros(config):
    app, _ = criar_app(config, _eventos())
    ecra = app.ecra_agenda
    assert not ecra.botao_limpar.visible  # sem texto, sem cruz
    ecra._escolher_categoria("desporto")
    ecra.pesquisa.value = "fado"
    ecra.pesquisar("fado")
    assert ecra.botao_limpar.visible and ecra.texto == "fado"
    ecra._limpar_pesquisa()
    assert ecra.pesquisa.value == "" and ecra.texto == "" and not ecra.botao_limpar.visible
    assert ecra.categorias == {"desporto"}  # voltam os filtros de antes da pesquisa
