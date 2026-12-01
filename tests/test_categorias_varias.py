"""Categorias em união (várias ao mesmo tempo) e Grátis em interseção."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import agenda
from tests.conftest import fazer_evento
from tests.test_views import AGORA, criar_app, textos

BASE = datetime(2026, 11, 16, 0, 0, tzinfo=UTC)


def _eventos():
    fado = fazer_evento(1, "Noite de Fado", BASE + timedelta(hours=21))
    peca = replace(fazer_evento(2, "Peça Infantil", BASE + timedelta(hours=18),
                                categoria="teatro"), preco="Entrada livre")
    jogo = fazer_evento(3, "Jogo da Briosa", BASE + timedelta(hours=16), categoria="desporto")
    return [fado, peca, jogo]


def test_filtrar_varias_categorias_e_uniao():
    nomes = [e.titulo for e in agenda.filtrar(_eventos(), periodo="hoje", agora=AGORA,
                                              categoria={"musica", "teatro"})]
    assert nomes == ["Peça Infantil", "Noite de Fado"]
    assert [e.titulo for e in agenda.filtrar(_eventos(), periodo="hoje", agora=AGORA,
                                             categoria="teatro")] == ["Peça Infantil"]


def test_gratis_e_intersecao_com_as_categorias():
    nomes = [e.titulo for e in agenda.filtrar(_eventos(), periodo="hoje", agora=AGORA,
                                              categoria={"musica", "teatro"}, so_gratis=True)]
    assert nomes == ["Peça Infantil"]


def test_tocar_noutra_categoria_acumula_e_segundo_toque_tira(config):
    cfg = replace(config, categorias={"musica": "Música", "teatro": "Teatro",
                                      "desporto": "Desporto", "outro": "Outros"})
    app, _ = criar_app(cfg, _eventos())
    ecra = app.ecra_agenda
    ecra._escolher_categoria("musica")
    ecra._escolher_categoria("teatro")
    assert ecra.categorias == {"musica", "teatro"}
    tudo = textos(ecra.lista)
    assert "Noite de Fado" in tudo and "Peça Infantil" in tudo and "Jogo da Briosa" not in tudo
    ecra._escolher_categoria("musica")  # segundo toque: só essa sai
    assert ecra.categorias == {"teatro"}
    assert "Noite de Fado" not in textos(ecra.lista)
