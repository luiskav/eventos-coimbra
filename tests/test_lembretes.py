"""Lembretes dos favoritos (versão 1.1) e "novos" nos spots (fase 1b)."""
import asyncio
from datetime import UTC, datetime

import flet_notifications as ftn

import lembretes
from tests.conftest import fazer_evento
from tests.test_views import criar_app, textos

AGORA = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def _quando(plano, tipo):
    return next(lembrete for lembrete in plano if lembrete.id % 4 == tipo)


def test_evento_de_um_dia_vespera_as_19_e_3_horas_antes():
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC),
                      local="Salão Brazil, Largo do Poço 3")
    plano = lembretes.do_evento(ev)
    vespera = _quando(plano, lembretes.VESPERA)
    assert vespera.quando == datetime(2026, 12, 18, 19, 0, tzinfo=UTC)  # inverno: UTC = Lisboa
    assert vespera.texto == "Amanhã às 22:00 · Salão Brazil"
    assert vespera.titulo == "Stone Dead" and vespera.rota == "/evento/10"
    no_dia = _quando(plano, lembretes.NO_DIA)
    assert no_dia.quando == datetime(2026, 12, 19, 19, 0, tzinfo=UTC)
    assert no_dia.texto == "Hoje às 22:00 · Salão Brazil"
    assert {lembrete.id for lembrete in plano} == {41, 42}


def test_hora_de_verao_e_evento_sem_hora():
    ev = fazer_evento(3, "Feira do livro", datetime(2027, 6, 10, 23, 0, tzinfo=UTC))  # 00:00 Lx
    plano = lembretes.do_evento(ev)
    assert len(plano) == 1  # sem hora marcada: só a véspera
    assert plano[0].quando == datetime(2027, 6, 10, 18, 0, tzinfo=UTC)  # 19:00 em Lisboa
    assert plano[0].texto == "Amanhã · Sala Exemplo"


def test_varios_dias_comeca_e_termina_amanha():
    ev = fazer_evento(7, "Exposição", datetime(2026, 12, 20, 10, 0, tzinfo=UTC),
                      fim=datetime(2027, 1, 31, 18, 0, tzinfo=UTC), local="Convento")
    plano = lembretes.do_evento(ev)
    assert [lembrete.texto for lembrete in plano] == ["Começa amanhã · Convento",
                                                      "Termina amanhã · Convento"]
    assert plano[1].quando == datetime(2027, 1, 30, 19, 0, tzinfo=UTC)


def test_planear_so_favoritos_futuros_por_ordem_e_com_limite():
    perto = fazer_evento(1, "Hoje à noite", datetime(2026, 12, 16, 21, 0, tzinfo=UTC))
    longe = fazer_evento(2, "Para a semana", datetime(2026, 12, 23, 21, 0, tzinfo=UTC))
    outro = fazer_evento(3, "Não guardado", datetime(2026, 12, 17, 21, 0, tzinfo=UTC))
    plano = lembretes.planear([longe, perto, outro], {1, 2}, AGORA)
    # a véspera do "Hoje à noite" já passou; fica o "3 h antes"
    assert [(lembrete.id, lembrete.quando.day) for lembrete in plano] == \
        [(6, 16), (9, 22), (10, 23)]
    assert len(lembretes.planear([longe, perto], {1, 2}, AGORA, maximo=1)) == 1
    assert lembretes.assinatura(plano) != lembretes.assinatura(plano[:2])


def test_textos_em_ingles():
    import i18n
    i18n.definir("en")
    ev = fazer_evento(1, "Gig", datetime(2026, 12, 19, 22, 0, tzinfo=UTC), local="Salão Brazil")
    assert [lembrete.texto for lembrete in lembretes.do_evento(ev)] == \
        ["Tomorrow at 22:00 · Salão Brazil", "Today at 22:00 · Salão Brazil"]


class NotificacoesFalsas:
    def __init__(self, autorizar=True):
        self.agendadas: dict[int, dict] = {}
        self.pedidos = 0
        self.autorizar = autorizar
        self.cancelamentos = 0

    async def are_notifications_enabled(self):
        return self.ativas

    async def request_permissions(self):
        self.pedidos += 1
        return self.autorizar

    async def get_pending(self):
        return [ftn.PendingNotification(id=i) for i in self.agendadas]

    async def cancel_all_pending(self):
        self.cancelamentos += 1
        self.agendadas.clear()

    async def schedule(self, id, *, when, title, body, payload, options):
        self.agendadas[id] = {"when": when, "title": title, "body": body, "payload": payload}


def _app_com_notificacoes(config, eventos, autorizar=True):
    app, pagina = criar_app(config, eventos)
    app.notificacoes = NotificacoesFalsas(autorizar)
    app.notificacoes.ativas = False
    app._ftn = ftn
    return app, pagina


def test_guardar_favorito_pede_autorizacao_uma_vez_e_agenda(config, monkeypatch):
    monkeypatch.setattr("app.datetime", type("D", (), {"now": staticmethod(lambda tz: AGORA)}))
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    ev2 = fazer_evento(11, "Outro", datetime(2026, 12, 20, 22, 0, tzinfo=UTC))
    app, _ = _app_com_notificacoes(config, [ev, ev2])
    asyncio.run(app.alternar_favorito(ev))
    assert app.notificacoes.pedidos == 1
    assert set(app.notificacoes.agendadas) == {41, 42}
    assert app.notificacoes.agendadas[41]["payload"] == "/evento/10"
    asyncio.run(app.alternar_favorito(ev2))
    assert app.notificacoes.pedidos == 1  # o pedido do Android só aparece uma vez
    assert set(app.notificacoes.agendadas) == {41, 42, 45, 46}
    cancelamentos = app.notificacoes.cancelamentos
    asyncio.run(app.sincronizar_lembretes())  # nada mudou: não reagenda
    assert app.notificacoes.cancelamentos == cancelamentos
    asyncio.run(app.alternar_favorito(ev))  # retirar dos favoritos tira os lembretes
    assert set(app.notificacoes.agendadas) == {45, 46}


def test_interruptor_desliga_os_lembretes_e_aparece_no_sobre(config, monkeypatch):
    monkeypatch.setattr("app.datetime", type("D", (), {"now": staticmethod(lambda tz: AGORA)}))
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    app, _ = _app_com_notificacoes(config, [ev])
    asyncio.run(app.alternar_favorito(ev))
    app.navegar("/sobre")
    assert "Lembretes dos favoritos" in textos(app.page.views[0])
    asyncio.run(app.mudar_lembretes(False))
    assert app.notificacoes.agendadas == {}
    asyncio.run(app.mudar_lembretes(True))
    assert set(app.notificacoes.agendadas) == {41, 42}


def test_sem_autorizacao_avisa(config):
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    app, pagina = _app_com_notificacoes(config, [ev], autorizar=False)
    assert asyncio.run(app.pedir_autorizacao_lembretes()) is False
    assert app.lembretes_pedido is True


def test_no_site_nao_ha_lembretes_nem_interruptor(config):
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    app, _ = criar_app(config, [ev])
    assert app.notificacoes is None
    asyncio.run(app.alternar_favorito(ev))  # sem erro
    app.navegar("/sobre")
    assert "Lembretes dos favoritos" not in textos(app.page.views[0])


def test_tocar_na_notificacao_abre_o_evento(config):
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    app, _ = _app_com_notificacoes(config, [ev])
    app._ao_tocar_notificacao(type("E", (), {"payload": "/evento/10"})())
    assert app.evento_aberto == ev


def test_spot_mostra_novos_desde_a_ultima_visita(config):
    tagv = "Teatro Académico de Gil Vicente (TAGV)"
    eventos = [fazer_evento(i, f"Peça {i}", datetime(2026, 12, 20 + i, 21, 0, tzinfo=UTC),
                            local=tagv) for i in (1, 2)]
    app, _ = criar_app(config, eventos)
    asyncio.run(app.alternar_spot(tagv))
    assert app.spots_vistos[tagv] == 2 and app.novos_no_spot(tagv) == 0
    app.eventos = eventos + [fazer_evento(7, "Peça nova", datetime(2026, 12, 28, 21, 0,
                                                                   tzinfo=UTC), local=tagv)]
    assert app.novos_no_spot(tagv) == 1 and app.ha_novos_nos_spots()
    app.navegar("/spots")
    assert "1 novo" in textos(app.page.views[0])
    asyncio.run(app.marcar_spots_vistos())
    assert app.novos_no_spot(tagv) == 0


def test_calendario_tem_pontos_nos_dias_dos_favoritos_e_escolhe_datas(config):
    from datetime import date

    from views import calendario

    expo = fazer_evento(5, "Expo", datetime(2026, 12, 20, 10, 0, tzinfo=UTC),
                        fim=datetime(2027, 2, 1, 18, 0, tzinfo=UTC))
    feira = fazer_evento(6, "Feira", datetime(2026, 12, 18, 10, 0, tzinfo=UTC),
                         fim=datetime(2026, 12, 19, 18, 0, tzinfo=UTC))
    concerto = fazer_evento(7, "Concerto", datetime(2026, 12, 23, 21, 0, tzinfo=UTC))
    assert calendario.dias_com_favoritos([expo, feira, concerto], {5, 6}) == {
        date(2026, 12, 20), date(2027, 2, 1), date(2026, 12, 18), date(2026, 12, 19)}
    semanas = calendario.semanas(2026, 12)
    assert semanas[0][:2] == [None, date(2026, 12, 1)]  # 1 de dezembro de 2026 é terça

    app, _ = criar_app(config, [feira, concerto])
    app.favoritos.ids = {6}
    escolhidas = []
    cal = calendario.Calendario(app, lambda a, b: escolhidas.append((a, b)))
    cal.mes = (2026, 12)
    cal.desenhar()
    dias = {c.data: c for linha in cal.grelha.controls[1:] for c in linha.controls if c.data}
    ponto = dias[date(2026, 12, 18)].content.controls[1]
    assert ponto.bgcolor == config.cor_destaque
    assert dias[date(2026, 12, 23)].content.controls[1].bgcolor is None
    cal.tocar(date(2026, 12, 23))
    cal.tocar(date(2026, 12, 27))
    assert cal.escolha() == (date(2026, 12, 23), date(2026, 12, 27))
    cal.tocar(date(2026, 12, 24))  # 3.º toque recomeça
    assert cal.escolha() == (date(2026, 12, 24), date(2026, 12, 24))
    cal._confirmar()
    assert escolhidas == [(date(2026, 12, 24), date(2026, 12, 24))]


def test_calendario_cabe_em_telemoveis_estreitos():
    from views import calendario

    for largura in (330, 360, 390, 393, 411, 1280, None):
        lado = calendario.lado_do_dia(largura)
        total = (7 * lado + 6 * calendario.ESPACO + 2 * calendario.MARGEM_DENTRO
                 + 2 * calendario.MARGEM_ECRA)
        assert total <= (largura or 360), largura
    assert calendario.lado_do_dia(1280) == calendario.LADO_MAXIMO


def test_abrir_evento_e_guardar_favorito_nao_trocam_a_lista(config):
    """A vista e a lista do separador são as mesmas: a posição na lista mantém-se."""
    eventos = [fazer_evento(i, f"Evento {i}", datetime(2026, 12, 20, 21, 0, tzinfo=UTC))
               for i in range(1, 4)]
    app, pagina = criar_app(config, eventos)
    vista, lista = pagina.views[0], app.ecra_agenda.lista
    app.abrir_evento(eventos[1])
    assert pagina.views[0] is vista and len(pagina.views) == 2
    app.fechar_evento()
    asyncio.run(app.alternar_favorito(eventos[2]))
    assert pagina.views[0] is vista and app.ecra_agenda.lista is lista
    app.navegar("/favoritos")
    favoritos = pagina.views[0]
    lista_fav = app._listas.get("favoritos")
    asyncio.run(app.alternar_favorito(eventos[1]))
    assert pagina.views[0] is favoritos and app._listas["favoritos"] is lista_fav
    app.navegar("/")
    assert pagina.views[0] is vista


def test_pede_no_arranque_uma_vez_por_versao(config):
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    app, _ = _app_com_notificacoes(config, [ev])
    app.lembretes_pedido = False
    asyncio.run(app.pedir_lembretes_no_arranque())
    assert app.notificacoes.pedidos == 1
    asyncio.run(app.pedir_lembretes_no_arranque())
    assert app.notificacoes.pedidos == 1


def test_nao_pede_no_arranque_se_ja_estiverem_ativas(config):
    ev = fazer_evento(10, "Stone Dead", datetime(2026, 12, 19, 22, 0, tzinfo=UTC))
    app, _ = _app_com_notificacoes(config, [ev])
    app.lembretes_pedido = False
    app.notificacoes.ativas = True
    asyncio.run(app.pedir_lembretes_no_arranque())
    assert app.notificacoes.pedidos == 0
    assert app.lembretes_pedido is True
