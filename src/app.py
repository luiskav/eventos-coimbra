"""Classe App: estado da aplicação e navegação entre ecrãs (Fase 3, tarefa 3.5).

- page.views[0] é a vista principal, com a barra de navegação em baixo
  (Agenda / Favoritos / Sobre).
- O detalhe de um evento é uma segunda vista por cima; o botão Voltar do
  Android (ou a seta da barra) fecha-a através de page.on_view_pop.

Cada ecrã tem o seu endereço (versão beta), definitivo e partilhável:
  /             agenda
  /favoritos    os meus eventos (favoritos)
  /spots        os meus spots (locais favoritos)
  /sobre        sobre
  /evento/123   detalhe do evento 123 (o id do evento no Supabase)
No site, o botão "voltar" do browser volta ao ecrã anterior em vez de sair.
"""

import asyncio
import json
import sys
import time
from datetime import UTC, datetime

import flet as ft

import agenda
import i18n
import lembretes
import remoto
import spots
from config import Config, carregar_config
from data import CacheEventos, FonteDados
from favoritos import Favoritos
from i18n import t
from metricas import Metricas
from spots import Spots
from theme import FONTES, construir_tema
from views import ecra_arranque, ecra_evento, ecra_favoritos, ecra_sobre, ecra_spots
from views.ecra_agenda import EcraAgenda

SEPARADORES = ["agenda", "favoritos", "spots", "sobre"]
ROTAS = {"agenda": "/", "favoritos": "/favoritos", "spots": "/spots", "sobre": "/sobre"}



# Separadores da barra de baixo: (ícone, ícone escolhido, texto)
ICONES_BARRA = [
    (ft.Icons.CALENDAR_MONTH_OUTLINED, ft.Icons.CALENDAR_MONTH, "nav_agenda"),
    (ft.Icons.FAVORITE_BORDER, ft.Icons.FAVORITE, "nav_favoritos"),
    (ft.Icons.PLACE_OUTLINED, ft.Icons.PLACE, "nav_spots"),
    (ft.Icons.INFO_OUTLINE, ft.Icons.INFO, "nav_sobre"),
]


ATUALIZAR_APOS_S = 30 * 60  # ao voltar à app, só vai à rede se a leitura tiver +30 min
ALTURA_BARRA = 76  # barra de baixo (Agenda, Eventos, Spots, Sobre), sem a margem do sistema
# Alguns Android (ex.: OnePlus com botões ◁ ○ ☰) não dizem à app a altura da barra do
# sistema (chega 0). Nesses casos reserva-se esta margem, que cobre a barra de botões.
MARGEM_ANDROID_PADRAO = 48
# Faixa "Instala a app" no site, só em telemóveis Android. Depois de fechada no ✕,
# não volta a aparecer nesse browser durante 30 dias.
CHAVE_FAIXA_APP = "faixa_app_fechada_em"
# Lembretes dos favoritos (versão 1.1, ver lembretes.py): ligados por omissão; o pedido de
# autorização do Android 13+ só aparece quando se guarda o primeiro evento.
CHAVE_LEMBRETES = "eventos.lembretes"
CHAVE_LEMBRETES_PEDIDO = "eventos.lembretes_pedido"
CHAVE_LEMBRETES_PLANO = "eventos.lembretes_plano"
# Spots: o maior id de evento já visto em cada spot, para mostrar "3 novos"
CHAVE_SPOTS_VISTOS = "eventos.spots_vistos"
FAIXA_APP_PAUSA_S = 30 * 24 * 3600


def deve_atualizar(atualizado_em: float | None, agora: float, a_carregar: bool,
                   intervalo_s: float = ATUALIZAR_APOS_S) -> bool:
    """Voltar à app (app ou separador do site de novo à vista) → atualizar os eventos?
    Não se já estiver a carregar, nem se a última leitura for recente."""
    if a_carregar:
        return False
    return atualizado_em is None or agora - atualizado_em >= intervalo_s


class _Escolha:
    """Imita o evento da NavigationBar (e.control.selected_index)."""

    def __init__(self, indice: int):
        self.control = type("Separador", (), {"selected_index": indice})()


class App:
    def __init__(self, page: ft.Page, config: Config | None = None,
                 dados: FonteDados | None = None, armazenamento=None):
        self.page = page
        self.config = config or carregar_config()
        self.config_base = self.config  # a de dentro da app; o remoto sobrepõe-se a esta
        self.dados = dados or FonteDados(self.config)
        armazenamento = armazenamento if armazenamento is not None else ft.SharedPreferences()
        self.armazenamento = armazenamento
        # FASE 4: favoritos (antes disso, não há coração nos cartões)
        self.favoritos = Favoritos(armazenamento)
        self.spots = Spots(armazenamento)  # locais favoritos
        self.spots_abertos: set[str] = set()  # spots com todos os eventos à vista
        self.cache = CacheEventos(armazenamento)  # bloco G: cópia local dos eventos
        self.a_carregar = True
        self.eventos = []
        self.destaques: list[int] = []  # ids dos eventos patrocinados ativos hoje
        self.separador = 0
        self.evento_aberto = None
        self.rota_pendente: str | None = None  # /evento/123 antes de os eventos chegarem
        self.ecra_agenda: EcraAgenda | None = None
        self.metricas = Metricas(self.config)  # A1: contadores anónimos por evento
        self.atualizado_em: float | None = None  # time.monotonic() da última leitura da rede
        self.erro_lembretes = ""  # último erro ao agendar (aparece no teste do Sobre)
        self.notificacoes = None  # serviço de notificações (só na app, ver preparar_lembretes)
        self.lembretes_ligados = True
        self.lembretes_pedido = False
        self.spots_vistos: dict[str, int] = {}  # spot -> maior id de evento já visto
        # vistas, zonas e listas de cada separador, guardadas para manter a posição
        self._vistas: dict[str, ft.View] = {}
        self._areas: dict[str, ft.SafeArea] = {}
        self._listas: dict[str, ft.ListView] = {}

    # ------------------------------------------------------------------
    async def iniciar(self):
        """Arranque em duas fases (bloco G, passos 26 e 29).

        1. Mostra logo o ecrã de arranque animado e, se houver, os eventos
           guardados no dispositivo da última vez.
        2. Lê os eventos da rede e atualiza o ecrã sem ninguém ter de esperar.
        """
        cfg = self.config
        self.page.title = cfg.nome
        self.page.fonts = FONTES
        self.page.theme = construir_tema(cfg)
        self.page.dark_theme = self.page.theme
        self.page.theme_mode = ft.ThemeMode.DARK
        await self.carregar_idioma()
        await self.carregar_remoto_guardado()
        await self.carregar_faixa_app()
        cfg = self.config
        self._aplicar_locale()
        self.page.bgcolor = cfg.cor_fundo
        self.page.on_view_pop = self._ao_voltar
        self.page.on_resize = self._ao_redimensionar
        self._largo = self.ecra_largo()
        # Android 15+: a app desenha por baixo da barra do sistema (botões ◁ ○ ☰ ou o
        # traço dos gestos); quando essa margem muda, redesenha a barra de baixo
        self.page.on_media_change = self._ao_mudar_media
        # no arranque o Android ainda não disse a medida (chega 0): não se usa já a
        # margem padrão, para a barra não saltar; volta-se a ler depois de abrir a agenda
        self._margem_baixo = self._ler_margem(padrao=False) or 0
        self.page.on_route_change = self._ao_mudar_rota
        # app aberta há horas em segundo plano: ao voltar a ela, vai buscar os eventos novos
        self.page.on_app_lifecycle_state_change = self._ao_mudar_estado
        rota_inicial = getattr(self.page, "route", None) or "/"  # ex.: link partilhado
        self.page.views.clear()
        arranque = ecra_arranque.construir(cfg, textos=self.config_base, na_app=not self.e_site())
        self.page.views.append(arranque)
        self.page.update()
        mostrado_em = time.monotonic()
        # no site, o ponto amarelo a rodar (igual ao ecrã HTML); na app o ícone fica parado
        # e o nome e a frase aparecem devagar por baixo
        if self.e_site():
            self._animacao = asyncio.ensure_future(ecra_arranque.animar(self.page, arranque))
        else:
            self._animacao = asyncio.ensure_future(ecra_arranque.revelar(self.page, arranque))

        await self.favoritos.carregar()  # FASE 4
        await self.spots.carregar()
        await self.carregar_spots_vistos()
        await self.preparar_lembretes()
        guardados = await self.cache.ler()
        if guardados:
            self.eventos = guardados
            self.dados.origem = "cache"
        self.ecra_agenda = EcraAgenda(self)
        # na app, deixa a frase de abertura à vista um instante (no site não espera)
        falta = ecra_arranque.espera_que_falta(time.monotonic() - mostrado_em, self.e_site())
        if falta:
            await asyncio.sleep(falta)
        self.aplicar_rota(rota_inicial)  # agenda (ou o ecrã do link) com o que já há
        self._ao_mudar_media()  # se o Android continuar a dizer 0, entra a margem padrão

        await self.atualizar_da_rede(guardados)

    # ------------------------------------------------------------------
    # Língua da interface (PT | EN)
    # ------------------------------------------------------------------
    async def carregar_idioma(self):
        """A escolha guardada; na primeira visita, a língua do dispositivo."""
        try:
            guardado = await self.armazenamento.get(i18n.CHAVE_PREFERENCIA)
        except Exception:
            guardado = None
        if guardado in i18n.IDIOMAS:
            i18n.definir(guardado)
            return
        i18n.definir(i18n.a_partir_do_dispositivo(await self._linguas_do_dispositivo()))

    async def _linguas_do_dispositivo(self) -> list[str]:
        try:
            info = await self.page.get_device_info()
        except Exception:
            return []
        linguas = [getattr(info, "language", None)]  # browser
        linguas += [getattr(loc, "language_code", None)
                    for loc in (getattr(info, "locales", None) or [])]  # Android
        return [c for c in linguas if isinstance(c, str) and c]

    def _aplicar_locale(self):
        """Calendário e textos do sistema na língua da interface."""
        local = ft.Locale("en", "GB") if i18n.idioma() == "en" else ft.Locale("pt", "PT")
        self.page.locale_configuration = ft.LocaleConfiguration(
            supported_locales=[ft.Locale("pt", "PT"), ft.Locale("en", "GB")],
            current_locale=local)

    def pedir_idioma(self, codigo: str):
        if codigo != i18n.idioma():
            self._agendar(self.mudar_idioma, codigo)

    async def mudar_idioma(self, codigo: str):
        i18n.definir(codigo)
        try:
            await self.armazenamento.set(i18n.CHAVE_PREFERENCIA, i18n.idioma())
        except Exception:
            pass
        self._aplicar_locale()
        self.ecra_agenda = EcraAgenda(self, anterior=self.ecra_agenda)
        self.mostrar()
        await self.sincronizar_lembretes()  # os textos dos lembretes mudam de língua

    # ------------------------------------------------------------------
    # Configuração remota (textos, categorias, aviso... sem nova versão da app)
    # ------------------------------------------------------------------
    def usar_remoto(self, dados) -> bool:
        """Aplica a configuração remota sobre a de dentro da app. True se algo mudou."""
        novo, ignorados = remoto.aplicar(self.config_base, dados)
        for motivo in ignorados:
            print(f"config remota: ignorado {motivo}")
        mudou = novo != self.config
        self.config = novo
        self.dados.config = novo
        self.metricas.config = novo
        return mudou

    async def carregar_remoto_guardado(self):
        """A cópia da última vez, para o arranque já sair com os textos certos."""
        try:
            texto = await self.armazenamento.get(remoto.CHAVE_CACHE)
            if texto:
                self.usar_remoto(json.loads(texto))
        except Exception:
            pass

    def _ler_remoto(self):
        endereco = remoto.url(self.config_base)
        if not endereco:
            return None
        try:
            return self.dados.http_get(endereco, {})
        except Exception:
            return None  # sem rede ou sem ficheiro: fica a cópia guardada

    async def _em_fundo(self, funcao):
        if sys.platform == "emscripten":  # no browser não há threads
            await asyncio.sleep(0)  # deixa o ecrã desenhar-se antes do pedido
            return funcao()
        return await asyncio.to_thread(funcao)

    async def atualizar_remoto(self):
        dados = await self._em_fundo(self._ler_remoto)
        if not isinstance(dados, dict):
            return
        if self.usar_remoto(dados):
            mexido = self.ecra_agenda is not None and self.ecra_agenda.mexido
            self.ecra_agenda = EcraAgenda(self, anterior=self.ecra_agenda if mexido else None)
        try:
            await self.armazenamento.set(remoto.CHAVE_CACHE, json.dumps(dados))
        except Exception:
            pass

    # Telemóvel (estreito): cartões com miniatura. A partir daqui (tablet, PC): grelha
    # com imagem grande. Igual ao "md" da grelha (componentes.COLUNAS_GRELHA).
    LARGURA_GRELHA = 768

    def ecra_largo(self) -> bool:
        largura = getattr(self.page, "width", None)
        return isinstance(largura, int | float) and largura >= self.LARGURA_GRELHA

    def margem_sistema_baixo(self) -> float:
        """Altura (em pontos) que a barra de navegação do Android ocupa por cima da app.
        0 no site, no iPhone sem barra e nos testes. É o último valor medido com o
        teclado fechado (ver `_ler_margem`)."""
        return getattr(self, "_margem_baixo", 0) or 0

    def _ler_margem(self, padrao: bool = True):
        """Lê a margem da barra do sistema. Devolve None com o teclado aberto: nessa
        altura o Android mexe nas margens e não as queremos seguir (fazia a pesquisa
        perder o foco e o teclado fechar logo a seguir a abrir)."""
        media = getattr(self.page, "media", None)
        if media is None:
            self.margem_padrao = padrao and self.e_android()
            return MARGEM_ANDROID_PADRAO if self.margem_padrao else 0
        teclado = getattr(getattr(media, "view_insets", None), "bottom", 0) or 0
        if teclado > 0:
            return None
        valores = []
        for nome in ("padding", "view_padding"):
            margens = getattr(media, nome, None)
            valores.append(getattr(margens, "bottom", 0) or 0)
        margem = max(0, min(max(valores), 120))  # limite contra valores absurdos
        self.margem_padrao = padrao and margem == 0 and self.e_android()
        return MARGEM_ANDROID_PADRAO if self.margem_padrao else margem

    def e_android(self) -> bool:
        """App instalada num Android (no browser do telemóvel é o site, não conta)."""
        plataforma = getattr(self.page, "platform", None)
        return plataforma == ft.PagePlatform.ANDROID and not self.e_site()

    def _ao_mudar_media(self, e=None):
        """A barra do sistema apareceu, mudou, o ecrã rodou ou o teclado abriu: ajusta só
        a altura da barra de baixo, sem redesenhar o ecrã (a pesquisa não perde o foco).
        Com o teclado aberto a margem fica a 0, para não sobrar uma faixa vazia por cima
        do teclado; ao fechar, volta a margem guardada."""
        margem = self._ler_margem()
        if margem is not None:
            self._margem_baixo = margem
        visivel = 0 if margem is None else margem
        barra = getattr(self, "barra", None)
        if barra is None or barra.height == ALTURA_BARRA + visivel:
            return
        barra.height = ALTURA_BARRA + visivel
        barra.padding = ft.Padding.only(left=4, right=4, top=10, bottom=6 + visivel)
        try:
            barra.update()
        except Exception:  # noqa: BLE001 - barra ainda não está no ecrã
            pass

    def _ao_redimensionar(self, e=None):
        """Ao passar de estreito a largo (ou o contrário), redesenha os cartões."""
        largo = self.ecra_largo()
        if largo != getattr(self, "_largo", None):
            self._largo = largo
            if getattr(self, "ecra_agenda", None) is not None:
                self.ecra_agenda.atualizar(redesenhar=True)

    def e_site(self) -> bool:
        return bool(getattr(self.page, "web", False)) or sys.platform == "emscripten"

    async def atualizar_da_rede(self, guardados=None):
        await self.atualizar_remoto()
        eventos = await self._em_fundo(self.dados.carregar)
        self.destaques = await self._em_fundo(self.dados.ids_destaque)
        if self.dados.origem == "exemplo" and guardados:
            self.dados.origem = "cache"  # sem rede: melhor os guardados do que os de exemplo
        else:
            self.eventos = eventos
            if self.dados.origem == "supabase":
                await self.cache.guardar(eventos)
        self.a_carregar = False
        self.atualizado_em = time.monotonic()
        self.ecra_agenda.atualizar()
        self._agendar(self.sincronizar_lembretes)  # horas ou locais podem ter mudado
        sem_referencia = [n for n in self.spots.nomes if n not in self.spots_vistos]
        if sem_referencia:  # spots seguidos antes da versão 1.1: começam sem "novos"
            self._agendar(self.marcar_spots_vistos, sem_referencia)
        if self.rota_pendente:
            rota, self.rota_pendente = self.rota_pendente, None
            self.aplicar_rota(rota)
        else:
            self.mostrar()

    def agora(self) -> datetime:
        return agenda.agora_local()

    # ------------------------------------------------------------------
    # Navegação
    # ------------------------------------------------------------------
    def vista_principal(self) -> ft.View:
        """A vista do separador escolhido. A vista, a zona do conteúdo e a lista de cada
        separador são sempre os mesmos objetos (só o conteúdo muda): assim, ao abrir um
        evento ou guardar um favorito, a lista não volta ao topo."""
        nome = SEPARADORES[self.separador]
        if nome == "agenda":
            conteudo = self.ecra_agenda.controlo
        elif nome == "favoritos":
            conteudo = ecra_favoritos.construir(self)
        elif nome == "spots":
            conteudo = ecra_spots.construir(self)
        else:
            conteudo = ecra_sobre.construir(self)
        if nome != "agenda" and isinstance(conteudo, ft.ListView):
            lista = self._listas.get(nome)
            if lista is None:
                self._listas[nome] = conteudo
            else:  # a mesma lista, com os cartões novos: mantém a posição
                lista.controls = conteudo.controls
                conteudo = lista

        cfg = self.config
        area = self._areas.get(nome)
        if area is None or area.content is not conteudo:
            area = ft.SafeArea(content=conteudo, expand=True, avoid_intrusions_bottom=False)
            self._areas[nome] = area
        # A barra de baixo vai no corpo do ecrã (e não em `bottom_appbar`): aí o Flet
        # recebe a altura verdadeira da barra do Android (◁ ○ ☰). Dentro de
        # `bottom_appbar` essa altura chegava a 0 e os botões do sistema tapavam a nossa.
        self.barra = self.barra_de_baixo()
        corpo: list[ft.Control] = []
        if self.mostra_faixa_app():
            corpo.append(self.faixa_app())
        corpo += [area, self.barra]
        vista = self._vistas.get(nome)
        if vista is None:
            vista = ft.View(route=ROTAS[nome], bgcolor=cfg.cor_fundo,
                            controls=[ft.Column(corpo, spacing=0, expand=True)], padding=0)
            self._vistas[nome] = vista
        else:
            vista.bgcolor = cfg.cor_fundo
            vista.controls[0].controls = corpo
        return vista

    # ------------------------------------------------------------------
    # Faixa "Instala a app" (só no site, só em telemóveis Android)
    # ------------------------------------------------------------------
    async def carregar_faixa_app(self):
        try:
            valor = await self.armazenamento.get(CHAVE_FAIXA_APP)
            self._faixa_fechada_em = float(valor) if valor else None
        except Exception:  # armazenamento indisponível: mostra a faixa
            self._faixa_fechada_em = None

    def mostra_faixa_app(self) -> bool:
        """No browser de um telemóvel Android, com a app publicada na Play Store
        (`app_android`), a faixa ligada (`faixa_app`) e não fechada nos últimos 30 dias."""
        cfg = self.config
        if not (self.e_site() and getattr(self.page, "platform", None) == ft.PagePlatform.ANDROID):
            return False
        if cfg.funcionalidades.get("app_android") is not True or not cfg.ativo("faixa_app"):
            return False
        if not cfg.url_loja:
            return False
        fechada = getattr(self, "_faixa_fechada_em", None)
        return fechada is None or time.time() - fechada >= FAIXA_APP_PAUSA_S

    def faixa_app(self) -> ft.Container:
        cfg = self.config
        return ft.Container(
            content=ft.Row([
                ft.Image(src="icon.png", width=40, height=40, border_radius=10),
                ft.Column([
                    ft.Text(t("faixa_app_titulo"), size=14, weight=ft.FontWeight.W_600,
                            color=cfg.cor_texto, font_family=cfg.fonte_destaque),
                    ft.Text(t("faixa_app_texto"), size=12, color=cfg.cor_texto_2),
                ], spacing=0, tight=True, expand=True),
                ft.Container(
                    content=ft.Text(t("faixa_app_instalar"), size=14, color=cfg.cor_fundo,
                                    font_family=cfg.fonte_destaque),
                    bgcolor=cfg.cor_destaque, border_radius=999,
                    padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                    url=cfg.url_loja, ink=True,
                ),
                ft.IconButton(ft.Icons.CLOSE, icon_size=18, icon_color=cfg.cor_texto_2,
                              tooltip=t("faixa_app_fechar"),
                              on_click=lambda e: self.fechar_faixa_app()),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=cfg.cor_superficie,
            padding=ft.Padding.only(left=12, right=4, top=8, bottom=8),
        )

    def fechar_faixa_app(self):
        self._faixa_fechada_em = time.time()
        self._agendar(self._guardar_faixa_fechada, self._faixa_fechada_em)
        self.mostrar()

    async def _guardar_faixa_fechada(self, quando: float):
        try:
            await self.armazenamento.set(CHAVE_FAIXA_APP, str(quando))
        except Exception:
            pass

    def barra_de_baixo(self) -> ft.Container:
        """Barra feita à medida (a NavigationBar alinhava à esquerda os textos em 2
        linhas, como "Os meus eventos"). O separador escolhido tem o ícone escuro
        sobre o amarelo das pílulas; os textos ficam sempre centrados."""
        cfg = self.config
        itens = []
        novos_spots = self.ha_novos_nos_spots()
        for indice, (icone, icone_escolhido, chave) in enumerate(ICONES_BARRA):
            escolhido = indice == self.separador
            simbolo: ft.Control = ft.Icon(icone_escolhido if escolhido else icone, size=24,
                                          color=cfg.cor_fundo if escolhido else cfg.cor_texto_2)
            if chave == "nav_spots" and novos_spots and not escolhido:
                # ponto amarelo: há eventos novos nos spots que segues
                simbolo = ft.Stack([simbolo, ft.Container(
                    width=9, height=9, bgcolor=cfg.cor_destaque, border_radius=5,
                    right=0, top=0)], width=28, height=26)
            itens.append(ft.Container(
                content=ft.Column([
                    ft.Container(
                        simbolo,
                        bgcolor=cfg.cor_destaque if escolhido else None,
                        border_radius=16, width=60, height=32,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(t(chave), size=12, max_lines=1, no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER,
                            color=cfg.cor_texto if escolhido else cfg.cor_texto_2,
                            weight=ft.FontWeight.W_600 if escolhido else None),
                ], spacing=4, tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                expand=1,
                alignment=ft.Alignment.TOP_CENTER,
                on_click=lambda e, i=indice: self._ao_mudar_separador(_Escolha(i)),
                data=indice,
            ))
        # a barra cresce para baixo o espaço da barra do sistema, para os botões do
        # Android (◁ ○ ☰) ficarem por baixo dos nossos separadores e não por cima
        margem = self.margem_sistema_baixo()
        return ft.Container(
            content=ft.Row(itens, spacing=0, vertical_alignment=ft.CrossAxisAlignment.START),
            bgcolor=cfg.cor_superficie,
            height=ALTURA_BARRA + margem,
            padding=ft.Padding.only(left=4, right=4, top=10, bottom=6 + margem),
        )

    def construir_vistas(self) -> list[ft.View]:
        vistas = [self.vista_principal()]
        if self.evento_aberto is not None:
            vistas.append(ecra_evento.construir(self, self.evento_aberto))
        return vistas

    def mostrar(self):
        self.page.views.clear()
        self.page.views.extend(self.construir_vistas())
        self.page.update()

    def redesenhar(self):
        self.page.update()

    # ------------------------------------------------------------------
    # Endereços (rotas)
    # ------------------------------------------------------------------
    def rota_atual(self) -> str:
        if self.evento_aberto is not None:
            return f"/evento/{self.evento_aberto.id}"
        return ROTAS[SEPARADORES[self.separador]]

    def aplicar_rota(self, rota: str):
        """Mostra o ecrã de um endereço. Não muda o endereço (ver navegar)."""
        partes = [p for p in (rota or "/").split("?")[0].strip("/").split("/") if p]
        estava_nos_spots = self.evento_aberto is None and SEPARADORES[self.separador] == "spots"
        self.evento_aberto = None
        if len(partes) == 2 and partes[0] == "evento" and partes[1].isdigit():
            evento_id = int(partes[1])
            evento = next((e for e in self.eventos if e.id == evento_id), None)
            if evento is None and self.a_carregar:
                self.rota_pendente = rota  # abre quando os eventos chegarem
            elif evento is None:
                # Fora da agenda (ex.: já passou): o link continua válido, com uma nota
                evento = self.dados.evento(evento_id)
                if evento is None:
                    self._avisar(t("evento_nao_existe"))
                    self._agendar(self._mudar_endereco, self.rota_atual())
            if evento is not None:
                self.evento_aberto = evento
                self.contar(evento, "abrir")
        elif partes and partes[0] in SEPARADORES:
            self.separador = SEPARADORES.index(partes[0])
        else:
            self.separador = 0
        if estava_nos_spots and SEPARADORES[self.separador] != "spots":
            # saiu dos spots depois de ver os "novos": passam a vistos
            self._agendar(self.marcar_spots_vistos)
        self.mostrar()

    def navegar(self, rota: str):
        """Mostra o ecrã e muda o endereço (no site, cria uma entrada no histórico)."""
        self.aplicar_rota(rota)
        self._agendar(self._mudar_endereco, self.rota_atual())

    async def _mudar_endereco(self, rota: str):
        if getattr(self.page, "route", None) != rota:
            await self.page.push_route(rota)

    def _ao_mudar_rota(self, e):
        """Botões voltar/avançar do browser, ou um link aberto com a app já aberta."""
        if e.route != self.rota_atual():
            self.aplicar_rota(e.route)

    def _ao_mudar_separador(self, e):
        self.navegar(ROTAS[SEPARADORES[int(e.control.selected_index)]])

    def abrir_evento(self, evento):
        self.navegar(f"/evento/{evento.id}")

    def fechar_evento(self):
        self.navegar(ROTAS[SEPARADORES[self.separador]])

    def _ao_voltar(self, e):
        self.fechar_evento()

    def _avisar(self, texto: str):
        try:
            self.page.show_dialog(ft.SnackBar(ft.Text(texto)))
        except Exception:
            pass

    def _ao_mudar_estado(self, e):
        """Quando a app volta ao ecrã (ou o separador do site volta a estar à vista),
        atualiza os eventos se a última leitura já tiver mais de ATUALIZAR_APOS_S."""
        estado = getattr(e, "state", None)
        if estado not in (ft.AppLifecycleState.RESUME, ft.AppLifecycleState.SHOW):
            return
        if deve_atualizar(self.atualizado_em, time.monotonic(), self.a_carregar):
            self.recarregar()

    def recarregar(self):
        self.a_carregar = True
        self._agendar(self.atualizar_da_rede, self.eventos)

    # ------------------------------------------------------------------
    # A1: contadores anónimos (nunca atrasam nem partem a app)
    # ------------------------------------------------------------------
    def contar(self, evento, tipo: str):
        try:
            pedido = self.metricas.pedido(getattr(evento, "id", evento), tipo)
            if pedido is not None:
                self._agendar(self._enviar_metrica, pedido)
        except Exception:
            pass

    async def _enviar_metrica(self, pedido):
        await self._em_fundo(lambda: self.metricas.enviar_pedido(pedido))

    async def contar_ja(self, evento, tipo: str):
        """Igual a contar(), para usar dentro de funções async (sem agendar outra tarefa)."""
        try:
            pedido = self.metricas.pedido(getattr(evento, "id", evento), tipo)
            if pedido is not None:
                await self._enviar_metrica(pedido)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Lembretes dos favoritos (versão 1.1): notificações locais, só na app
    # ------------------------------------------------------------------
    def lembretes_disponiveis(self) -> bool:
        return self.e_android()

    async def _ler_preferencia(self, chave: str, padrao):
        try:
            valor = await self.armazenamento.get(chave)
        except Exception:
            return padrao
        return padrao if valor is None else valor

    async def _guardar_preferencia(self, chave: str, valor) -> None:
        try:
            await self.armazenamento.set(chave, valor)
        except Exception:
            pass

    async def preparar_lembretes(self):
        """Cria o serviço de notificações (só na app Android). Não pede nada ao utilizador."""
        if not self.lembretes_disponiveis():
            return
        try:
            import flet_notifications as ftn
        except ImportError:  # app gerada sem a extensão
            return
        self._ftn = ftn
        self.notificacoes = ftn.Notifications(android_default_icon=lembretes.ICONE_ANDROID,
                                              on_tap=self._ao_tocar_notificacao)
        self.lembretes_ligados = await self._ler_preferencia(CHAVE_LEMBRETES, True) is True
        self.lembretes_pedido = await self._ler_preferencia(CHAVE_LEMBRETES_PEDIDO,
                                                            False) is True

    def _ao_tocar_notificacao(self, e):
        rota = getattr(e, "payload", None) or ""
        if rota.startswith("/evento/"):
            self.navegar(rota)

    async def pedir_autorizacao_lembretes(self) -> bool:
        """O pedido do Android 13+ ("Permitir notificações?"), feito uma vez só."""
        if self.notificacoes is None or not self.lembretes_ligados:
            return False
        self.lembretes_pedido = True
        await self._guardar_preferencia(CHAVE_LEMBRETES_PEDIDO, True)
        try:
            autorizado = await self.notificacoes.request_permissions()
        except Exception:
            return False
        if not autorizado:
            self._avisar(t("lembretes_negados"))
        return bool(autorizado)

    def pedir_mudar_lembretes(self, ligados: bool):
        self._agendar(self.mudar_lembretes, ligados)

    async def mudar_lembretes(self, ligados: bool):
        """Interruptor do Sobre. Ao ligar, volta a pedir autorização se for preciso."""
        self.lembretes_ligados = ligados
        await self._guardar_preferencia(CHAVE_LEMBRETES, ligados)
        if ligados and self.notificacoes is not None:
            self.lembretes_pedido = True
            await self._guardar_preferencia(CHAVE_LEMBRETES_PEDIDO, True)
            try:
                if not await self.notificacoes.request_permissions():
                    self._avisar(t("lembretes_negados"))
            except Exception:
                pass
        await self.sincronizar_lembretes()
        self.mostrar()

    def pedir_teste_lembretes(self):
        self._agendar(self.testar_lembretes)

    async def testar_lembretes(self):
        """Botão do Sobre: mostra já uma notificação e diz o que o telemóvel respondeu
        (autorização, quantos lembretes estão agendados e o último erro)."""
        if self.notificacoes is None:
            return
        erro = ""
        autorizado = False
        try:
            autorizado = bool(await self.notificacoes.request_permissions())
            if autorizado:
                opcoes = self._ftn.NotificationOptions(android=self._ftn.AndroidOptions(
                    channel=self._ftn.NotificationChannel(
                        id=lembretes.CANAL, name=t("lembretes_canal"),
                        description=t("lembretes_canal_desc"))))
                await self.notificacoes.show(id=1, title=t("lembretes_teste_titulo"),
                                             body=t("lembretes_teste_texto"), options=opcoes)
            await self._guardar_preferencia(CHAVE_LEMBRETES_PLANO, None)  # força reagendar
            await self.sincronizar_lembretes()
        except Exception as e:
            erro = f" · {type(e).__name__}: {e}"
        pendentes = "?"
        try:
            pendentes = str(len(await self.notificacoes.get_pending()))
        except Exception as e:
            erro = erro or f" · {type(e).__name__}: {e}"
        erro = erro or (f" · {self.erro_lembretes}" if self.erro_lembretes else "")
        self._avisar(t("lembretes_diagnostico", autorizado=t("sim" if autorizado else "nao"),
                       pendentes=pendentes, erro=erro[:200]))

    async def sincronizar_lembretes(self):
        """Põe as notificações agendadas no telemóvel iguais ao plano (lembretes.planear).
        Só mexe quando o plano mudou, para não reagendar tudo a cada arranque."""
        if self.notificacoes is None:
            return
        plano = (lembretes.planear(self.eventos, self.favoritos.ids, datetime.now(UTC))
                 if self.lembretes_ligados else [])
        assinatura = lembretes.assinatura(plano)
        ftn = self._ftn
        try:
            guardada = await self._ler_preferencia(CHAVE_LEMBRETES_PLANO, None)
            pendentes = {p.id for p in await self.notificacoes.get_pending()}
            if assinatura == guardada and pendentes == {lembrete.id for lembrete in plano}:
                return
            await self.notificacoes.cancel_all_pending()
            opcoes = ftn.NotificationOptions(android=ftn.AndroidOptions(
                channel=ftn.NotificationChannel(id=lembretes.CANAL,
                                                name=t("lembretes_canal"),
                                                description=t("lembretes_canal_desc"))))
            for lembrete in plano:
                await self.notificacoes.schedule(
                    lembrete.id, when=lembrete.quando, title=lembrete.titulo,
                    body=lembrete.texto, payload=lembrete.rota, options=opcoes)
            await self._guardar_preferencia(CHAVE_LEMBRETES_PLANO, assinatura)
        except Exception as erro:  # nunca deixa um lembrete estragar a app
            self.erro_lembretes = f"{type(erro).__name__}: {erro}"
            print(f"Lembretes: {self.erro_lembretes}")
        else:
            self.erro_lembretes = ""

    # ------------------------------------------------------------------
    # Spots: "3 novos" desde a última visita (versão 1.1, fase 1b)
    # ------------------------------------------------------------------
    async def carregar_spots_vistos(self):
        valor = await self._ler_preferencia(CHAVE_SPOTS_VISTOS, None)
        try:
            dados = json.loads(valor) if valor else {}
            self.spots_vistos = {str(k): int(v) for k, v in dados.items()}
        except (TypeError, ValueError):
            self.spots_vistos = {}

    def novos_no_spot(self, nome: str) -> int:
        """Eventos do spot que apareceram depois da última visita (ids maiores)."""
        visto = self.spots_vistos.get(nome)
        if visto is None:
            return 0
        return sum(1 for ev in spots.eventos_do_spot(self.eventos, nome) if ev.id > visto)

    def ha_novos_nos_spots(self) -> bool:
        return any(self.novos_no_spot(nome) for nome in self.spots.nomes)

    async def marcar_spots_vistos(self, nomes=None):
        """Guarda o maior id de evento de cada spot (fica tudo visto)."""
        if not self.eventos or self.a_carregar:
            return
        for nome in (nomes if nomes is not None else self.spots.nomes):
            ids = [ev.id for ev in spots.eventos_do_spot(self.eventos, nome)]
            self.spots_vistos[nome] = max(ids, default=max(ev.id for ev in self.eventos))
        self.spots_vistos = {k: v for k, v in self.spots_vistos.items()
                             if k in self.spots.nomes}
        await self._guardar_preferencia(CHAVE_SPOTS_VISTOS, json.dumps(self.spots_vistos))

    # ------------------------------------------------------------------
    # FASE 4: ações assíncronas (favoritos e partilha)
    # ------------------------------------------------------------------
    def _agendar(self, funcao, *args):
        self.page.run_task(funcao, *args)

    def pedir_alternar_favorito(self, evento):
        self._agendar(self.alternar_favorito, evento)

    async def alternar_favorito(self, evento):
        await self.favoritos.alternar(evento.id)
        if self.favoritos.contem(evento.id):
            await self.contar_ja(evento, "favorito")
        self.ecra_agenda.atualizar()
        self.mostrar()
        if self.favoritos.contem(evento.id) and not self.lembretes_pedido:
            await self.pedir_autorizacao_lembretes()
        await self.sincronizar_lembretes()

    def pedir_alternar_spot(self, nome: str):
        self._agendar(self.alternar_spot, nome)

    async def alternar_spot(self, nome: str):
        guardado = await self.spots.alternar(nome)
        if guardado:  # um spot novo começa sem "novos": conta só o que aparecer depois
            await self.marcar_spots_vistos([nome])
        self._avisar(t("spot_guardado" if guardado else "spot_retirado",
                       nome=nome.split(",")[0].strip()))
        self.mostrar()

    def abrir_fechar_spot(self, nome: str):
        self.spots_abertos ^= {nome}
        self.mostrar()

    def pedir_partilha(self, evento):
        self._agendar(self.partilhar, evento)

    async def partilhar(self, evento):
        texto = agenda.texto_partilha(evento, self.config.nome, self.config.url_site)
        await self._partilhar_texto(texto, evento.titulo)
        await self.contar_ja(evento, "partilhar")

    def pedir_partilha_app(self):
        self._agendar(self.partilhar_app)

    async def partilhar_app(self):
        cfg = self.config
        texto = f"{cfg.nome}: {cfg.texto('slogan')}"
        if cfg.url_site:
            texto += f"\n{cfg.url_site}"
        await self._partilhar_texto(texto, cfg.nome)

    async def _partilhar_texto(self, texto: str, assunto: str):
        try:
            await ft.Share().share_text(texto, subject=assunto)
        except Exception:
            # Sem partilha nativa (alguns browsers): copia para a área de transferência
            await ft.Clipboard().set(texto)
            self.page.show_dialog(ft.SnackBar(ft.Text(t("texto_copiado"))))
