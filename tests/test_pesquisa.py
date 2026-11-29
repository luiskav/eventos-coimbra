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
