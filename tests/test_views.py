"""Testes dos ecrãs sem abrir janela (Fase 3, tarefa 3.10; Fase 4).

Constroem os controlos com uma página falsa e verificam o que lá aparece.
"""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import flet as ft

from app import ALTURA_BARRA, MARGEM_ANDROID_PADRAO, App
from data import FonteDados
from tests.conftest import fazer_evento
from tests.test_favoritos import ArmazenamentoFalso
from views import ecra_evento, ecra_favoritos, ecra_sobre
from views.ecra_agenda import EcraAgenda

AGORA = datetime(2026, 11, 16, 9, 0)


class PaginaFalsa:
    def __init__(self):
        self.views, self.atualizacoes, self.tarefas = [], 0, []
        self.title = self.theme = self.on_view_pop = None
        self.route, self.rotas = "/", []

    async def push_route(self, rota):
        self.route = rota
        self.rotas.append(rota)

    def update(self):
        self.atualizacoes += 1

    def run_task(self, funcao, *args):
        self.tarefas.append(funcao)
        try:
            asyncio.get_running_loop().create_task(funcao(*args))  # como o Flet faz
        except RuntimeError:
            asyncio.run(funcao(*args))

    def show_dialog(self, dialogo):
        pass


class AppTeste(App):
    def agora(self):
        return AGORA


def criar_app(config, eventos):
    pagina = PaginaFalsa()
    dados = FonteDados(config, http_get=lambda url, cab: [])
    app = AppTeste(pagina, config=config, dados=dados, armazenamento=ArmazenamentoFalso())
    asyncio.run(app.iniciar())
    app.eventos = eventos
    app.ecra_agenda.atualizar()
    return app, pagina


def textos(controlo) -> list[str]:
    """Todos os textos dentro de um controlo (procura recursiva)."""
    encontrados = []

    def visitar(c):
        if isinstance(c, ft.Text) and c.value:
            encontrados.append(c.value)
        for nome in ("content", "controls", "title", "subtitle", "leading", "trailing",
                     "label"):
            filho = getattr(c, nome, None)
            if isinstance(filho, list):
                for f in filho:
                    visitar(f)
            elif isinstance(filho, ft.Control):
                visitar(filho)

    visitar(controlo)
    return encontrados


def test_agenda_mostra_dias_e_eventos(config, eventos):
    app, pagina = criar_app(config, eventos)
    t = textos(app.ecra_agenda.lista)
    assert "Hoje em Coimbra" in t and "Segunda, 16 de novembro" in t
    assert "Hoje" in t and "Concerto de Fado" in t
    assert "Festival de Inverno" not in t  # está a mais de 30 dias
    assert len(pagina.views) == 1


def test_agenda_filtra_por_categoria_e_texto(config, eventos):
    app, _ = criar_app(config, eventos)
    ecra: EcraAgenda = app.ecra_agenda
    ecra.periodo = "30_dias"
    ecra._escolher_categoria("teatro")
    assert "Peça Infantil" in textos(ecra.lista) and "Concerto de Fado" not in textos(ecra.lista)
    ecra._escolher_categoria("teatro")  # segundo toque limpa o filtro
    ecra.texto = "zzz"
    ecra.atualizar()
    assert "Não há eventos para estes filtros." in textos(ecra.lista)


def test_abrir_e_fechar_evento(config, eventos):
    app, pagina = criar_app(config, eventos)
    app.abrir_evento(eventos[0])
    assert len(pagina.views) == 2 and pagina.views[1].route == "/evento/1"
    assert "Concerto de Fado" in textos(pagina.views[1].controls[0])
    assert pagina.route == "/evento/1"
    app._ao_voltar(None)
    assert len(pagina.views) == 1 and pagina.route == "/"


def test_detalhe_tem_links(config, eventos):
    app, _ = criar_app(config, eventos)
    vista = ecra_evento.construir(app, eventos[0])
    coluna = vista.controls[0]
    urls = [c.url for c in coluna.controls if getattr(c, "url", None)]
    urls += [b.url for c in coluna.controls if isinstance(c, ft.Row)
             for b in c.controls if getattr(b, "url", None)]
    assert eventos[0].url in urls
    assert any("google.com/maps" in u for u in urls)
    assert any("calendar.google.com" in u for u in urls)


def test_favoritos(config, eventos):
    app, pagina = criar_app(config, eventos)
    assert "Ainda não guardaste eventos." in " ".join(textos(ecra_favoritos.construir(app)))
    app.pedir_alternar_favorito(eventos[2])
    assert app.favoritos.contem(3)
    assert "Jazz no Largo" in textos(ecra_favoritos.construir(app))


def test_mudar_separador_e_sobre(config, eventos):
    app, pagina = criar_app(config, eventos)

    class E:
        control = type("C", (), {"selected_index": 2})()

    app._ao_mudar_separador(E())
    assert app.separador == 2
    itens = app.barra.content.controls
    assert itens[2].content.controls[0].bgcolor == config.cor_destaque  # o escolhido
    itens[0].on_click(None)  # tocar na barra muda de separador
    assert app.separador == 0
    assert "Eventos Teste" in textos(ecra_sobre.construir(app))


# ---------- bloco G ----------
def test_arranque_e_esqueletos(config):
    from views import ecra_arranque

    vista = ecra_arranque.construir(config)
    assert "A preparar a agenda…" in textos(vista.controls[0])  # sem frases no config
    com_frases = replace(config, frases_sobre=["Frase um", "Frase dois"])
    assert "Frase um" in textos(ecra_arranque.construir(com_frases).controls[0])
    app, _ = criar_app(config, [])
    app.a_carregar = True
    app.ecra_agenda.atualizar()
    controlos = app.ecra_agenda.lista.controls
    assert len(controlos) == 2  # cabeçalho + grelha de cartões cinzentos
    assert len(controlos[1].content.controls) == 6


def test_cartoes_em_grelha_lado_a_lado_no_pc(config):
    from views.componentes import COLUNAS_GRELHA

    eventos = [fazer_evento(i, f"Evento {i}", AGORA.replace(hour=20, tzinfo=UTC))
               for i in range(1, 4)]
    app, _ = criar_app(config, eventos)
    grelhas = [c for c in app.ecra_agenda.lista.controls
               if isinstance(getattr(c, "content", None), ft.ResponsiveRow)]
    assert len(grelhas) == 1
    cartoes = grelhas[0].content.controls
    assert len(cartoes) == 3 and all(c.col == COLUNAS_GRELHA for c in cartoes)
    assert COLUNAS_GRELHA["xs"] == 12 and COLUNAS_GRELHA["lg"] == 4  # 1 no telemóvel, 3 no PC


def test_ver_mais(config):
    from datetime import UTC, timedelta
    from datetime import datetime as dt

    from tests.conftest import fazer_evento
    from views import ecra_agenda

    base = dt(2026, 11, 16, 20, 0, tzinfo=UTC)
    muitos = [fazer_evento(i, f"Evento {i}", base + timedelta(minutes=i)) for i in range(70)]
    app, _ = criar_app(config, muitos)
    t = textos(app.ecra_agenda.lista)
    assert f"Ver mais ({70 - ecra_agenda.POR_PAGINA})" in t and "Evento 69" not in t
    app.ecra_agenda._ver_mais()
    assert "Evento 69" in textos(app.ecra_agenda.lista)


def test_tema_escuro_e_letras(config):
    import theme

    t = theme.construir_tema(config)
    assert t.scaffold_bgcolor == config.cor_fundo and t.font_family == "Inter"
    app, pagina = criar_app(config, [])
    assert pagina.fonts == theme.FONTES and pagina.bgcolor == config.cor_fundo
    from pathlib import Path

    pasta = Path(__file__).resolve().parent.parent / "src" / "assets"
    assert all((pasta / ficheiro).exists() for ficheiro in theme.FONTES.values())


# ---------- versão beta ----------
def test_pesquisa_com_cantos_arredondados(config):
    app, _ = criar_app(config, [])
    caixa = app.ecra_agenda.caixa_pesquisa
    assert caixa.border_radius == 16 and caixa.content is app.ecra_agenda.pesquisa
    assert app.ecra_agenda.pesquisa.filled is False


def test_escolher_datas_no_calendario(config, eventos):
    from datetime import date

    app, _ = criar_app(config, eventos)
    ecra = app.ecra_agenda
    assert "Datas" in textos(ecra.lista)
    dia = eventos[0].inicio.date()
    ecra.escolher_datas(dia, dia)
    t = textos(ecra.lista)
    assert ecra.periodo == "datas" and f"{dia.day}/{dia.month}" in t
    assert eventos[0].titulo in t
    assert all(e.inicio.date() == dia for e in ecra.eventos_visiveis())
    ecra.escolher_datas(date(2027, 1, 10), date(2027, 1, 5))  # fim antes do início
    assert ecra.datas == (date(2027, 1, 10), date(2027, 1, 10))


def test_sobre_partilha_e_paginas_legais(config):
    from dataclasses import replace

    from views import ecra_sobre

    cfg = replace(config, url_site="https://exemplo.pt/app/", frases_sobre=["Frase A"],
                  contacto="ola@exemplo.pt", versao="0.9.0 beta")
    app, _ = criar_app(cfg, [])
    vista = ecra_sobre.construir(app)
    t = textos(vista)
    assert {"Partilhar", "Frase A", "Política de privacidade",
            "Termos de utilização", "Sugerir um evento"} <= set(t)
    assert any("Versão 0.9.0 beta" in x for x in t)
    assert cfg.url_pagina("termos") == "https://exemplo.pt/app/termos.html"


# ---------- endereços próprios (versão beta) ----------
def test_cada_ecra_tem_endereco(config, eventos):
    app, pagina = criar_app(config, eventos)

    class E:
        control = type("C", (), {"selected_index": 1})()

    app._ao_mudar_separador(E())
    assert pagina.route == "/favoritos" and pagina.views[0].route == "/favoritos"
    app.abrir_evento(eventos[1])
    assert pagina.rotas == ["/favoritos", "/evento/2"]


def test_botao_voltar_do_browser(config, eventos):
    app, pagina = criar_app(config, eventos)
    app.abrir_evento(eventos[0])

    class Rota:
        route = "/"

    app._ao_mudar_rota(Rota())  # o browser voltou para "/"
    assert app.evento_aberto is None and len(pagina.views) == 1


def test_link_partilhado_abre_o_evento(config, eventos):
    pagina = PaginaFalsa()
    pagina.route = "/evento/2"
    dados = FonteDados(config, http_get=lambda url, cab: [])
    dados.carregar = lambda agora_utc=None: eventos
    app = AppTeste(pagina, config=config, dados=dados, armazenamento=ArmazenamentoFalso())
    asyncio.run(app.iniciar())
    assert app.evento_aberto is eventos[1] and pagina.views[1].route == "/evento/2"


def test_link_de_evento_que_ja_nao_existe(config, eventos):
    app, pagina = criar_app(config, eventos)
    app.a_carregar = False
    app.dados.evento = lambda evento_id: None
    app.aplicar_rota("/evento/999")
    assert app.evento_aberto is None and len(pagina.views) == 1


def test_link_de_evento_que_ja_passou_continua_valido(config, eventos):
    from dataclasses import replace

    app, pagina = criar_app(config, eventos)
    app.a_carregar = False
    antigo = replace(eventos[0], id=500, inicio=datetime(2026, 10, 1, 20, 0, tzinfo=UTC),
                     fim=None)
    app.dados.evento = lambda evento_id: antigo if evento_id == 500 else None
    app.aplicar_rota("/evento/500")
    assert app.evento_aberto is antigo and pagina.views[1].route == "/evento/500"
    assert "Este evento já aconteceu." in textos(pagina.views[1].controls[0])
    # um evento ainda na agenda não tem a nota
    app.abrir_evento(eventos[0])
    assert "Este evento já aconteceu." not in textos(pagina.views[1].controls[0])


def test_ao_voltar_a_app_atualiza_so_se_a_leitura_for_antiga():
    """Feedback: com a app aberta, os eventos novos (ex.: Praxis) só apareciam depois
    de fechar e voltar a abrir. Agora, ao voltar à app, atualiza se passaram 30+ min."""
    from app import ATUALIZAR_APOS_S, deve_atualizar

    assert deve_atualizar(None, 100.0, a_carregar=False)
    assert not deve_atualizar(0.0, ATUALIZAR_APOS_S - 1, a_carregar=False)
    assert deve_atualizar(0.0, ATUALIZAR_APOS_S, a_carregar=False)
    assert not deve_atualizar(0.0, 10 * ATUALIZAR_APOS_S, a_carregar=True)


class _Margens:
    def __init__(self, baixo):
        self.bottom = baixo


class _Media:
    def __init__(self, baixo, reservado=0, teclado=0):
        self.padding, self.view_padding = _Margens(baixo), _Margens(reservado)
        self.view_insets = _Margens(teclado)


def test_barra_de_baixo_sobe_acima_da_barra_do_android(config):
    app, pagina = criar_app(config, [])
    assert app.barra_de_baixo().height == ALTURA_BARRA  # sem media (site/testes): igual
    vista = pagina.views[0]
    pagina.media = _Media(48)  # botões ◁ ○ ☰ do Android
    app._ao_mudar_media()
    assert app.barra.height == ALTURA_BARRA + 48 and app.barra.padding.bottom == 6 + 48
    assert pagina.views[0] is vista  # ajusta no sítio: não redesenha o ecrã
    assert app.barra_de_baixo().height == ALTURA_BARRA + 48
    pagina.media = _Media(0, reservado=24)  # gestos: usa a margem reservada
    app._ao_mudar_media()
    assert app.margem_sistema_baixo() == 24
    pagina.media = _Media(5000)
    app._ao_mudar_media()
    assert app.margem_sistema_baixo() == 120


def test_teclado_aberto_nao_mexe_na_barra(config):
    app, pagina = criar_app(config, [])
    pagina.media = _Media(48)
    app._ao_mudar_media()
    pesquisa = app.ecra_agenda.pesquisa
    pagina.media = _Media(0, reservado=0, teclado=300)  # teclado da pesquisa abriu
    app._ao_mudar_media()
    assert app.margem_sistema_baixo() == 48  # guardada para quando o teclado fechar
    assert app.barra.height == ALTURA_BARRA  # sem faixa vazia por cima do teclado
    assert app.ecra_agenda.pesquisa is pesquisa  # a pesquisa continua a mesma (foco)
    pagina.media = _Media(48)  # teclado fechou
    app._ao_mudar_media()
    assert app.barra.height == ALTURA_BARRA + 48


def test_android_sem_margem_usa_a_margem_padrao(config):
    app, pagina = criar_app(config, [])
    pagina.platform = ft.PagePlatform.ANDROID  # app instalada, Flet diz 0
    pagina.media = _Media(0)
    app._ao_mudar_media()
    assert app.margem_sistema_baixo() == MARGEM_ANDROID_PADRAO and app.margem_padrao
    assert app.barra.height == ALTURA_BARRA + MARGEM_ANDROID_PADRAO
    pagina.media = _Media(30)  # quando o Android disser a altura, usa a verdadeira
    app._ao_mudar_media()
    assert app.margem_sistema_baixo() == 30 and not app.margem_padrao
    pagina.web = True  # browser do telemóvel: o próprio browser trata da barra
    pagina.media = _Media(0)
    app._ao_mudar_media()
    assert app.margem_sistema_baixo() == 0


def _app_no_site_android(config, armazenamento=None):
    from dataclasses import replace
    cfg = replace(config, url_loja="https://play.google.com/store/apps/details?id=x",
                  funcionalidades={**config.funcionalidades, "app_android": True})
    pagina = PaginaFalsa()
    pagina.web, pagina.platform = True, ft.PagePlatform.ANDROID
    dados = FonteDados(cfg, http_get=lambda url, cab: [])
    app = AppTeste(pagina, config=cfg, dados=dados,
                   armazenamento=armazenamento or ArmazenamentoFalso())
    asyncio.run(app.iniciar())
    app.ecra_agenda.atualizar()
    app.mostrar()
    return app, pagina


def test_faixa_instala_a_app_so_no_site_em_android(config):
    app, pagina = _app_no_site_android(config)
    assert app.mostra_faixa_app()
    assert "My Own City para Android" in textos(pagina.views[0].controls[0])
    pagina.platform = ft.PagePlatform.IOS  # iPhone: ainda não há app
    assert not app.mostra_faixa_app()
    pagina.platform, pagina.web = ft.PagePlatform.ANDROID, False  # app instalada
    assert not app.mostra_faixa_app()


def test_faixa_desligada_pela_configuracao(config):
    app, _ = _app_no_site_android(config)
    app.config.funcionalidades["faixa_app"] = False
    assert not app.mostra_faixa_app()
    app.config.funcionalidades["faixa_app"] = True
    app.config.funcionalidades["app_android"] = False  # app ainda não publicada
    assert not app.mostra_faixa_app()


def test_fechar_a_faixa_esconde_por_30_dias(config):
    import time as relogio

    import app as modulo_app
    armazenamento = ArmazenamentoFalso()
    app, pagina = _app_no_site_android(config, armazenamento)
    app.fechar_faixa_app()
    assert not app.mostra_faixa_app()
    assert "My Own City para Android" not in textos(pagina.views[0].controls[0])
    # noutra visita, o mesmo browser lembra-se de que foi fechada
    app2, _ = _app_no_site_android(config, armazenamento)
    assert not app2.mostra_faixa_app()
    app2._faixa_fechada_em = relogio.time() - modulo_app.FAIXA_APP_PAUSA_S - 1
    assert app2.mostra_faixa_app()  # passados 30 dias, volta
