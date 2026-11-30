"""Configuração remota: mudar textos, categorias, aviso... sem nova versão da app."""
import asyncio
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import remoto
from data import FonteDados
from tests.conftest import fazer_evento
from tests.test_bloco_g import ArmazenamentoFalso
from tests.test_views import AppTeste, PaginaFalsa, textos

RAIZ = Path(__file__).resolve().parents[1]
URL = "https://myowncity.net/config-remoto.json"


# ----- validação -----
def test_aplica_campos_validos_e_ignora_os_errados(config):
    dados = {
        "slogan": "Novo slogan",
        "categorias": {"musica": "Música", "comedia": "Comédia"},
        "por_pagina": 5000,          # fora dos limites
        "url_sugerir": "javascript:alert(1)",  # só https
        "cor_fundo": "#FF0000",      # cores do tema nunca vêm de fora
        "nome": "Outro nome",        # idem
    }
    novo, ignorados = remoto.aplicar(config, dados)
    assert novo.slogan == "Novo slogan"
    assert list(novo.categorias) == ["musica", "comedia"]
    assert novo.por_pagina == config.por_pagina
    assert novo.url_sugerir == config.url_sugerir
    assert novo.cor_fundo == config.cor_fundo and novo.nome == config.nome
    assert len(ignorados) == 2


def test_lixo_nao_estraga_nada(config):
    for lixo in ([], "texto", None, {"categorias": {}}, {"aviso": {"link": "x"}}):
        novo, _ = remoto.aplicar(config, lixo)
        assert novo == config


def test_ficheiro_remoto_so_tem_campos_permitidos():
    cfg = json.loads((RAIZ / "src/conf/config.json").read_text(encoding="utf-8"))
    dados = json.loads(remoto.ficheiro_remoto(cfg))
    assert set(dados) <= set(remoto.CAMPOS)
    assert "categorias" in dados and "cor_fundo" not in dados and "nome" not in dados
    assert dados["categorias"] == cfg["categorias"]


def test_config_do_repositorio_e_valida_como_remota(config):
    cfg = json.loads((RAIZ / "src/conf/config.json").read_text(encoding="utf-8"))
    _, ignorados = remoto.aplicar(config, json.loads(remoto.ficheiro_remoto(cfg)))
    assert ignorados == []


def test_aviso_respeita_datas_e_lingua(config):
    cfg = replace(config, aviso={"texto": "Queima!", "texto_en": "Queima festival!",
                                 "link": "https://x.pt", "desde": "2027-05-01",
                                 "ate": "2027-05-10"})
    assert remoto.aviso_ativo(cfg, date(2027, 4, 30)) is None
    assert remoto.aviso_ativo(cfg, date(2027, 5, 3)) == ("Queima!", "https://x.pt")
    assert remoto.aviso_ativo(cfg, date(2027, 5, 3), "en")[0] == "Queima festival!"
    assert remoto.aviso_ativo(cfg, date(2027, 5, 11)) is None


def test_versao_minima():
    assert remoto.precisa_atualizar("0.9.0 beta", "1.0.0")
    assert not remoto.precisa_atualizar("1.0.0", "1.0.0")
    assert not remoto.precisa_atualizar("1.2.0", "1.0.5")
    assert not remoto.precisa_atualizar("0.9.0", "")


# ----- na app -----
def _app(config, resposta, armazenamento=None, web=False):
    pagina = PaginaFalsa()
    pagina.web = web

    def http_get(url, cab):
        return resposta if url == URL else []

    config = replace(config, url_site="https://myowncity.net", versao="0.9.0 beta")
    dados = FonteDados(config, http_get=http_get)
    app = AppTeste(pagina, config=config, dados=dados,
                   armazenamento=armazenamento or ArmazenamentoFalso())
    asyncio.run(app.iniciar())
    app.eventos = [fazer_evento(1, "Stand-up", datetime(2026, 11, 16, 21, 0, tzinfo=UTC),
                                categoria="comedia")]
    app.ecra_agenda.atualizar()
    return app


def test_app_usa_categorias_aviso_e_guarda_copia(config):
    resposta = {"categorias": {"musica": "Música", "comedia": "Comédia"},
                "aviso": {"texto": "Novidades no Sobre", "link": "https://myowncity.net"},
                "periodo_inicial": "tudo"}
    armazenamento = ArmazenamentoFalso()
    app = _app(config, resposta, armazenamento)
    t = textos(app.ecra_agenda.lista)
    assert "Comédia" in t and "Novidades no Sobre" in t
    assert app.ecra_agenda.periodo == "tudo"
    # sem rede na vez seguinte: usa a cópia guardada
    app2 = _app(config, None, armazenamento)
    assert "Comédia" in textos(app2.ecra_agenda.lista)


def test_interruptores_escondem_gratis(config):
    app = _app(config, {"funcionalidades": {"gratis": False}})
    assert "Grátis" not in textos(app.ecra_agenda.lista)


def test_nova_versao_so_na_app_e_nao_no_site(config):
    resposta = {"versao_minima": "1.0.0", "url_loja": "https://play.google.com/x"}
    assert "Há uma nova versão da app. Toca para atualizar." in textos(
        _app(config, resposta).ecra_agenda.lista)
    assert not any("nova versão" in x for x in textos(
        _app(config, resposta, web=True).ecra_agenda.lista))


def test_deploy_gera_o_ficheiro_remoto(tmp_path):
    from scripts import splash

    destino = splash.escrever_config_remoto(tmp_path)
    assert destino and json.loads(destino.read_text(encoding="utf-8"))["categorias"]
