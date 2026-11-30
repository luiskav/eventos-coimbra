"""Fecho do beta: "Amanhã", "Comprar bilhete" e estatísticas do site."""
from datetime import datetime

import agenda
from scripts import splash

TOKEN = "0123456789abcdef0123456789abcdef"


def test_amanha_e_o_dia_seguinte_inteiro():
    inicio, fim = agenda.intervalo("amanha", datetime(2026, 12, 31, 22, 0))
    assert (inicio, fim) == (datetime(2027, 1, 1), datetime(2027, 1, 2))
    assert list(agenda.PERIODOS)[:2] == ["hoje", "amanha"]


def test_reconhece_bilheteiras():
    assert agenda.e_bilheteira("https://tagv.bol.pt/Comprar/Bilhetes/1-x/")
    assert agenda.e_bilheteira("https://www.ticketline.pt/evento/x")
    assert agenda.e_bilheteira("https://feverup.com/m/287554")
    assert not agenda.e_bilheteira("https://tagv.pt/agenda/luana-do-bem/")
    assert not agenda.e_bilheteira(None)


def test_estatisticas_em_todas_as_paginas(tmp_path):
    (tmp_path / "evento").mkdir()
    for nome in ("index.html", "agenda.html", "evento/1.html"):
        (tmp_path / nome).write_text("<html><head><title>x</title></head></html>",
                                     encoding="utf-8")
    assert splash.juntar_estatisticas(tmp_path, TOKEN) == 3
    texto = (tmp_path / "evento/1.html").read_text(encoding="utf-8")
    assert "static.cloudflareinsights.com/beacon.min.js" in texto and TOKEN in texto
    assert splash.juntar_estatisticas(tmp_path, TOKEN) == 0  # não duplica


def test_sem_token_ou_token_invalido_nao_faz_nada(tmp_path):
    (tmp_path / "index.html").write_text("<head></head>", encoding="utf-8")
    assert splash.juntar_estatisticas(tmp_path, "") == 0
    assert splash.juntar_estatisticas(tmp_path, "<script>") == 0
