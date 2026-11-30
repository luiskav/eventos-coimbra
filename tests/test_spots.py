"""Os meus spots: locais favoritos."""
import asyncio
from datetime import UTC, datetime

import flet as ft

import spots
from tests.conftest import fazer_evento
from tests.test_favoritos import ArmazenamentoFalso
from tests.test_views import AGORA, criar_app, textos

TAGV = "Teatro Académico de Gil Vicente (TAGV), Praça da República, Coimbra"


def _ev(i, titulo, local, dia=5):
    return fazer_evento(i, titulo, datetime(2026, 12, dia, 21, 0, tzinfo=UTC), local=local)


def test_nome_e_correspondencia_do_spot():
    assert spots.nome_spot(TAGV) == "Teatro Académico de Gil Vicente (TAGV)"
    nome = spots.nome_spot(TAGV)
    assert spots.pertence("Teatro Academico de Gil Vicente", nome)
    assert spots.pertence("auditório TAGV", nome)  # pela sigla
    assert not spots.pertence("Convento São Francisco", nome)
    assert not spots.pertence("Restaurante Etagvale", nome)  # a sigla tem de ser palavra


def test_guardar_retirar_e_persistir():
    armazenamento = ArmazenamentoFalso()
    lista = spots.Spots(armazenamento)
    assert asyncio.run(lista.alternar(TAGV)) is True
    assert lista.contem("Teatro Academico de Gil Vicente")
    outra = spots.Spots(armazenamento)
    asyncio.run(outra.carregar())
    assert outra.nomes == ["Teatro Académico de Gil Vicente (TAGV)"]
    assert asyncio.run(outra.alternar("Teatro Académico de Gil Vicente (TAGV)")) is False
    assert outra.nomes == []


def test_sugestoes_sao_os_locais_com_mais_eventos_ainda_nao_seguidos():
    eventos = [_ev(1, "A", TAGV), _ev(2, "B", "Teatro Académico de Gil Vicente (TAGV)"),
               _ev(3, "C", "Convento São Francisco, Coimbra"),
               _ev(4, "D", "Convento São Francisco"), _ev(5, "E", "Convento São Francisco"),
               _ev(6, "F", "Sítio único")]
    assert spots.sugestoes(eventos, []) == [("Convento São Francisco", 3),
                                            ("Teatro Académico de Gil Vicente (TAGV)", 2)]
    assert [n for n, _ in spots.sugestoes(eventos, ["Convento São Francisco"])] == \
        ["Teatro Académico de Gil Vicente (TAGV)"]


def test_separador_spots_mostra_eventos_do_spot_e_sugestoes(config):
    eventos = [_ev(i, f"Peça {i}", TAGV, dia=i) for i in range(1, 6)]
    eventos += [_ev(9, "Feira", "Convento São Francisco", 9),
                _ev(10, "Feira 2", "Convento São Francisco", 10)]
    app, _ = criar_app(config, eventos)
    app.navegar("/spots")
    t = textos(app.page.views[0])
    assert "Os meus spots" in t and "Spots com mais eventos" in t
    asyncio.run(app.alternar_spot(TAGV))
    t = textos(app.page.views[0])
    assert "Teatro Académico de Gil Vicente (TAGV)" in t and "5 eventos para vir" in t
    assert "Peça 3" in t and "Peça 4" not in t and "Ver todos (5)" in t
    app.abrir_fechar_spot("Teatro Académico de Gil Vicente (TAGV)")
    assert "Peça 5" in textos(app.page.views[0])


def test_ecra_do_evento_tem_seguir_spot_e_barra_com_4_separadores(config):
    ev = _ev(1, "Peça", TAGV)
    app, _ = criar_app(config, [ev])
    app.abrir_evento(ev)
    assert "Seguir spot" in textos(app.page.views[-1])
    itens = app.page.views[0].bottom_appbar.content.controls
    textos_barra = [item.content.controls[1] for item in itens]
    assert [x.value for x in textos_barra] == \
        ["Agenda", "Eventos", "Spots", "Sobre"]
    assert all(x.text_align == ft.TextAlign.CENTER and x.max_lines == 1  # centrados, 1 linha
               for x in textos_barra)
    escolhido = itens[0].content.controls[0]  # Agenda: ícone escuro sobre o amarelo
    assert escolhido.bgcolor == config.cor_destaque
    assert escolhido.content.color == config.cor_fundo
    assert itens[1].content.controls[0].bgcolor is None
    assert AGORA  # (importado para o mesmo dia dos outros testes)
