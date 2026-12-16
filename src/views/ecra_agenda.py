"""Ecrã principal: lista de eventos com filtros (Fase 3, tarefas 3.6 e 3.7; pesquisa na
Fase 4; novo aspeto no bloco G, passo 28).

É uma classe porque guarda o estado dos filtros e só redesenha a lista quando
algo muda (assim a caixa de pesquisa não perde o foco enquanto se escreve).
O cabeçalho (título grande, pesquisa e filtros) é o primeiro elemento da lista,
por isso desliza com os eventos, como nas apps da Apple.
"""

from datetime import date, datetime, timedelta

import flet as ft

import agenda
import i18n
import remoto
import subcategorias
import theme
from i18n import t
from views.calendario import Calendario
from views.componentes import (
    cabecalho_dia,
    cartao_esqueleto,
    cartao_evento,
    grelha,
    mensagem_vazia,
)

POR_PAGINA = 60  # cartões desenhados de cada vez; "Ver mais" mostra os seguintes


class EcraAgenda:
    def __init__(self, app, anterior: "EcraAgenda | None" = None):
        """anterior: o ecrã antes de mudar de língua ou de chegar a configuração remota
        (mantém os filtros; no 2.º caso, só se a pessoa já tiver mexido neles)."""
        self.app = app
        cfg = app.config
        self.periodo = cfg.periodo_inicial if cfg.periodo_inicial in agenda.PERIODOS else "hoje"
        self.categorias: frozenset[str] = frozenset()  # várias ao mesmo tempo (união)
        # subcategorias (versão 1.1): só aparecem com uma única categoria escolhida
        self.subcategorias: frozenset[str] = frozenset()
        self.texto = ""
        # filtros de antes da pesquisa (período, categoria, grátis), repostos ao apagar o texto
        self.antes_da_pesquisa: tuple | None = None
        self.so_gratis = False  # ideia 2 do Palcus
        self.limite = self.por_pagina
        self.datas: tuple | None = None  # (data de início, data de fim), ambas incluídas
        self.mexido = False  # a pessoa já escolheu filtros ou pesquisou
        if anterior is not None:
            self.periodo, self.categorias, self.texto = (anterior.periodo, anterior.categorias,
                                                         anterior.texto)
            self.so_gratis, self.datas = anterior.so_gratis, anterior.datas
            self.subcategorias = anterior.subcategorias
            self.antes_da_pesquisa = anterior.antes_da_pesquisa
            self.mexido = True
        if not cfg.ativo("gratis"):
            self.so_gratis = False

        self.titulo = theme.titulo(cfg, "", 32)
        self.subtitulo = theme.secundario(cfg, "", 14)
        # FASE 4: pesquisa por texto. O fundo e os cantos arredondados vêm do Container:
        # um TextField "filled" sem borda desenha o fundo com cantos retos.
        # Cruz para apagar o texto todo de uma vez (só aparece quando há texto)
        self.botao_limpar = ft.IconButton(
            icon=ft.Icons.CLOSE_ROUNDED, icon_size=18, icon_color=cfg.cor_texto_2,
            tooltip=t("limpar_pesquisa"), visible=bool(self.texto),
            on_click=self._limpar_pesquisa,
        )
        self.pesquisa = ft.TextField(
            value=self.texto,
            suffix=self.botao_limpar,
            hint_text=t("pesquisar"),
            prefix_icon=ft.Icons.SEARCH,
            dense=True,
            filled=False,
            border=ft.NoInputBorder(),
            color=cfg.cor_texto,
            cursor_color=cfg.cor_destaque,
            hint_style=ft.TextStyle(color=cfg.cor_texto_2),
            on_change=self._ao_pesquisar,
        )
        self.caixa_pesquisa = ft.Container(
            content=self.pesquisa,
            bgcolor=cfg.cor_superficie_2,
            border_radius=16,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
        )
        # Escolha de datas no calendário (período "datas"), com pontos nos dias dos
        # eventos guardados (backlog #13)
        self.calendario = Calendario(app, self.escolher_datas)
        self.linha_periodos = ft.Row(scroll=ft.ScrollMode.HIDDEN, spacing=8)
        self.linha_categorias = ft.Row(scroll=ft.ScrollMode.HIDDEN, spacing=8)
        self.linha_subcategorias = ft.Row(scroll=ft.ScrollMode.HIDDEN, spacing=8,
                                          visible=False)
        # Língua (PT | EN), no canto superior direito, com o desenho das pílulas
        self.seletor_lingua = ft.Row(spacing=4, tight=True)
        self.linha_topo = ft.Row([ft.Container(self.subtitulo, expand=True),
                                  self.seletor_lingua],
                                 vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.aviso = ft.Container(visible=False)
        self.cabecalho = ft.Container(
            content=ft.Column(
                [self.linha_topo, self.titulo, self.caixa_pesquisa, self.linha_periodos,
                 self.linha_categorias, self.linha_subcategorias, self.aviso],
                spacing=12,
            ),
            padding=ft.Padding.only(left=20, right=20, top=12, bottom=4),
        )
        self.lista = ft.ListView(expand=True, spacing=0, padding=ft.Padding.only(bottom=24))
        self.controlo = self.lista
        self.atualizar()

    # ----- eventos da interface -----
    def _ao_pesquisar(self, e):
        self.pesquisar(e.control.value or "")

    def _limpar_pesquisa(self, e=None):
        """A cruz da caixa de pesquisa: apaga o texto todo e volta aos filtros de antes."""
        self.pesquisa.value = ""
        self.pesquisar("")

    @property
    def por_pagina(self) -> int:
        return self.app.config.por_pagina or POR_PAGINA

    def pesquisar(self, texto: str):
        """A pesquisa procura em tudo: todas as datas (de hoje em diante) e todas as
        categorias, por ordem cronológica. Se depois se tocar num período, categoria ou
        Grátis, a pesquisa fica limitada a isso. Ao apagar o texto, voltam os filtros
        de antes (se não tiverem sido mudados durante a pesquisa)."""
        texto = texto.strip()
        self.mexido = True
        if texto and not self.texto:
            self.antes_da_pesquisa = (self.periodo, self.categorias, self.so_gratis)
            self.periodo, self.categorias, self.so_gratis = "tudo", frozenset(), False
        elif not texto and self.texto and self.antes_da_pesquisa:
            self.periodo, self.categorias, self.so_gratis = self.antes_da_pesquisa
            self.antes_da_pesquisa = None
        self.texto = texto
        self.botao_limpar.visible = bool(texto)
        self.limite = self.por_pagina
        self.atualizar(redesenhar=True)

    def _mudou_filtro(self):
        """Um filtro escolhido durante a pesquisa fica, mesmo depois de apagar o texto."""
        self.mexido = True
        if self.texto:
            self.antes_da_pesquisa = None
        self.limite = self.por_pagina

    def limpar_filtros(self, e=None):
        self.categorias, self.so_gratis, self.periodo = frozenset(), False, "tudo"
        self.subcategorias = frozenset()
        self._mudou_filtro()
        self.atualizar(redesenhar=True)

    def _escolher_periodo(self, periodo: str):
        self.periodo = periodo
        self._mudou_filtro()
        self.atualizar(redesenhar=True)

    def _abrir_calendario(self, e=None):
        self.calendario.abrir(self.datas if self.periodo == "datas" else None)

    def escolher_datas(self, inicio: date, fim: date):
        self.datas = (inicio, max(inicio, fim))
        self.periodo = "datas"
        self._mudou_filtro()
        self.atualizar(redesenhar=True)

    def intervalo(self) -> tuple[datetime, datetime]:
        """(início, fim exclusivo) em hora local do período escolhido."""
        if self.periodo == "datas" and self.datas:
            inicio, fim = self.datas
            return (datetime(inicio.year, inicio.month, inicio.day),
                    datetime(fim.year, fim.month, fim.day) + timedelta(days=1))
        return agenda.intervalo(self.periodo, self.app.agora())

    def _escolher_categoria(self, categoria: str):
        """Liga ou desliga uma categoria; as outras escolhidas mantêm-se (união)."""
        self.categorias = self.categorias ^ {categoria}
        self.subcategorias = frozenset()  # as subcategorias são de uma categoria só
        self._mudou_filtro()
        self.atualizar(redesenhar=True)

    def _escolher_subcategoria(self, subcategoria: str):
        self.subcategorias = self.subcategorias ^ {subcategoria}
        self._mudou_filtro()
        self.atualizar(redesenhar=True)

    def categoria_unica(self) -> str | None:
        return next(iter(self.categorias)) if len(self.categorias) == 1 else None

    def subcategorias_disponiveis(self) -> list[tuple[str, str, int]]:
        """(código, nome, nº de eventos) das subcategorias com eventos no período, pela
        ordem da lista; "Outros" sempre no fim. Vazio se não houver uma só categoria."""
        categoria = self.categoria_unica()
        if categoria is None or categoria not in subcategorias.SUBCATEGORIAS:
            return []
        eventos = agenda.filtrar(self.app.eventos, entre=self.intervalo(),
                                 categoria=categoria, agora=self.app.agora(),
                                 so_gratis=self.so_gratis)
        contagem: dict[str, int] = {}
        for ev in eventos:
            codigo = ev.subcategoria if subcategorias.valida(categoria, ev.subcategoria) \
                else subcategorias.OUTROS
            contagem[codigo] = contagem.get(codigo, 0) + 1
        lingua = i18n.idioma()
        resultado = [(c, subcategorias.nome(categoria, c, lingua), contagem[c])
                     for c in subcategorias.SUBCATEGORIAS[categoria] if contagem.get(c)]
        # só "Outros" não ajuda a escolher nada: nesse caso não aparece a linha
        return [] if [c for c, _, _ in resultado] in ([], [subcategorias.OUTROS]) \
            else resultado

    def _alternar_gratis(self, e=None):
        self.so_gratis = not self.so_gratis
        self._mudou_filtro()
        self.atualizar(redesenhar=True)

    def _ver_mais(self, e=None):
        self.limite += self.por_pagina
        self.atualizar(redesenhar=True)

    # ----- desenho -----
    def eventos_visiveis(self):
        return agenda.filtrar(
            self.app.eventos,
            entre=self.intervalo(),
            categoria=self.categorias,
            texto=self.texto,
            agora=self.app.agora(),
            so_gratis=self.so_gratis,
            subcategoria=self.subcategorias if self.categoria_unica() else None,
        )

    def _desenhar_cabecalho(self):
        cfg = self.app.config
        agora = self.app.agora()
        if self.periodo == "datas" and self.datas:
            self.titulo.value = agenda.formatar_intervalo(*self.datas)
        elif self.texto and self.periodo == "tudo":
            self.titulo.value = t("titulo_pesquisa", texto=self.texto)
        else:
            self.titulo.value = t(f"titulo_{self.periodo}", cidade=cfg.cidade)
        self.subtitulo.value = agenda.formatar_intervalo(agora.date(), agora.date())
        self.seletor_lingua.controls = [
            theme.pilula(cfg, codigo.upper(), codigo == i18n.idioma(), pequena=True,
                         on_click=lambda e, c=codigo: self.app.pedir_idioma(c),
                         tooltip=t("mudar_lingua"))
            for codigo in i18n.IDIOMAS
        ]
        self.linha_periodos.controls = [
            theme.pilula(cfg, rotulo, codigo == self.periodo,
                         on_click=lambda e, c=codigo: self._escolher_periodo(c))
            for codigo, rotulo in agenda.periodos().items()
        ] + [
            theme.pilula(cfg, agenda.formatar_intervalo(*self.datas, curto=True)
                         if self.periodo == "datas" and self.datas else t("datas"),
                         self.periodo == "datas", icone=ft.Icons.CALENDAR_MONTH,
                         on_click=self._abrir_calendario)
        ]
        self.linha_categorias.controls = ([
            theme.pilula(cfg, t("gratis"), self.so_gratis, icone=ft.Icons.MONEY_OFF,
                         on_click=self._alternar_gratis)
        ] if cfg.ativo("gratis") else []) + [
            theme.pilula(cfg, rotulo, codigo in self.categorias,
                         icone=theme.icone_categoria(codigo),
                         on_click=lambda e, c=codigo: self._escolher_categoria(c))
            for codigo, rotulo in cfg.categorias_idioma().items()
        ]
        disponiveis = self.subcategorias_disponiveis()
        self.linha_subcategorias.visible = bool(disponiveis)
        self.linha_subcategorias.controls = [
            theme.pilula(cfg, rotulo, codigo in self.subcategorias, pequena=True,
                         on_click=lambda e, c=codigo: self._escolher_subcategoria(c))
            for codigo, rotulo, _ in disponiveis
        ]
        if self.app.dados.origem == "exemplo":
            self.aviso.content = theme.secundario(
                cfg, t("sem_ligacao"), 13,
                color="#FFB4B0")
            self.aviso.bgcolor = "#3A1517"
            self.aviso.padding = ft.Padding.symmetric(horizontal=12, vertical=8)
            self.aviso.border_radius = 12
            self.aviso.visible = True
        else:
            self.aviso.visible = False

    def atualizar(self, redesenhar: bool = False):
        self._desenhar_cabecalho()
        controlos: list[ft.Control] = [self.cabecalho, *self._faixas()]
        controlos.extend(self._destaques())

        if self.app.a_carregar and not self.app.eventos:
            controlos.append(grelha([cartao_esqueleto(self.app) for _ in range(6)]))
        else:
            hoje = self.app.agora().date()
            desde = self.intervalo()[0].date()
            no_fim = self.periodo == "tudo"  # exposições a decorrer no fim, não no topo
            visiveis = agenda.ordem_da_lista(self.eventos_visiveis(), desde, no_fim)
            for dia, eventos in agenda.agrupar_por_dia(visiveis[: self.limite], desde, no_fim):
                controlos.append(cabecalho_dia(self.app, dia, hoje))
                controlos.append(grelha([cartao_evento(self.app, ev, hoje) for ev in eventos]))
            if len(visiveis) > self.limite:
                controlos.append(ft.Container(
                    theme.botao(self.app.config, t("ver_mais", n=len(visiveis) - self.limite),
                                on_click=self._ver_mais),
                    padding=ft.Padding.symmetric(horizontal=16, vertical=12),
                    alignment=ft.Alignment.CENTER,
                ))
            if not visiveis:
                controlos.append(mensagem_vazia(self.app, t("sem_eventos")))
                if self.categorias or self.so_gratis or self.periodo != "tudo":
                    controlos.append(ft.Container(
                        theme.botao(self.app.config, t("limpar_filtros"),
                                    ft.Icons.FILTER_ALT_OFF, on_click=self.limpar_filtros),
                        alignment=ft.Alignment.CENTER,
                    ))
        self.lista.controls = controlos

        if redesenhar:
            self.app.redesenhar()


    def _destaques(self) -> list[ft.Control]:
        """Faixa dos patrocinados: só com linhas ativas na tabela `destaques`.
        Escondida durante a pesquisa e enquanto a agenda ainda está a carregar."""
        app = self.app
        if self.texto or not app.destaques or not app.config.ativo("destaques"):
            return []
        agora = app.agora()
        eventos = agenda.escolher_destaques(app.destaques, app.eventos, agora,
                                            self.categorias, self.so_gratis)
        return [faixa_destaques(app, eventos, agora.date())] if eventos else []

    def _faixas(self) -> list[ft.Control]:
        """Faixas da configuração remota: nova versão (só na app) e aviso do momento."""
        cfg, faixas = self.app.config, []
        if not self.app.e_site() and remoto.precisa_atualizar(cfg.versao, cfg.versao_minima):
            faixas.append(_faixa(cfg, ft.Icons.SYSTEM_UPDATE, t("nova_versao"), cfg.url_loja))
        aviso = remoto.aviso_ativo(cfg, self.app.agora().date(), i18n.idioma())
        if aviso:
            faixas.append(_faixa(cfg, ft.Icons.CAMPAIGN, *aviso))
        return faixas


def faixa_destaques(app, eventos, hoje: date) -> ft.Control:
    """Caixa "Em destaque" com o amarelo de realce e a etiqueta "Patrocinado"
    (a publicidade tem de ser reconhecível como tal)."""
    cfg = app.config
    etiqueta = ft.Container(
        content=ft.Text(t("patrocinado"), size=11, font_family=cfg.fonte_destaque,
                        color=cfg.cor_fundo),
        bgcolor=cfg.cor_destaque,
        border_radius=theme.RAIO_PILULA,
        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
    )
    cabecalho = ft.Container(
        content=ft.Row(
            [ft.Icon(ft.Icons.STAR_ROUNDED, size=20, color=cfg.cor_destaque),
             theme.destaque(cfg, t("em_destaque"), 17, expand=True),
             etiqueta],
            spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.only(left=14, top=12, right=12, bottom=2),
    )
    cartoes = [cartao_evento(app, ev, hoje, mostrar_dia=True) for ev in eventos]
    for ev in eventos:  # A1: quantas vezes cada destaque foi visto (1 por sessão)
        if hasattr(app, "contar"):
            app.contar(ev, "destaque_visto")
    return ft.Container(
        content=ft.Column([cabecalho, grelha(cartoes)], spacing=0),
        bgcolor=ft.Colors.with_opacity(0.08, cfg.cor_destaque),
        border=ft.Border.all(2, cfg.cor_destaque),
        border_radius=theme.RAIO_CARTAO + 4,
        padding=ft.Padding.only(bottom=6),
        margin=ft.Margin.only(left=12, top=10, right=12, bottom=4),
    )


def _faixa(cfg, icone, texto: str, link: str = "") -> ft.Control:
    conteudo = [ft.Icon(icone, size=20, color=cfg.cor_destaque),
                ft.Text(texto, size=14, color=cfg.cor_texto, expand=True)]
    if link:
        conteudo.append(ft.Icon(ft.Icons.CHEVRON_RIGHT, size=20, color=cfg.cor_texto_2))
    return ft.Container(
        content=ft.Row(conteudo, spacing=10),
        bgcolor=cfg.cor_superficie_2,
        border=ft.Border.all(1, ft.Colors.with_opacity(0.4, cfg.cor_destaque)),
        border_radius=14,
        padding=ft.Padding.symmetric(horizontal=14, vertical=12),
        margin=ft.Margin.symmetric(horizontal=16, vertical=4),
        url=link or None,
        ink=bool(link),
    )

