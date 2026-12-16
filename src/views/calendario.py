"""Calendário para escolher datas, com pontos nos dias dos eventos guardados (backlog #13).

Substitui o DateRangePicker do Material, que não deixa marcar dias. Escolhe-se um dia
(só esse) ou dois toques (de ... a ...). Os dias com eventos favoritos têm um ponto
amarelo por baixo do número.
"""

import calendar
from datetime import date, timedelta

import flet as ft

import agenda
import i18n
import theme
from agenda import hora_local
from i18n import t

MAX_DIAS_SEGUIDOS = 7  # exposições longas: ponto só no primeiro e no último dia
LADO_MAXIMO = 44       # cada dia é um quadrado de, no máximo, 44 px
ESPACO = 2             # entre dias
MARGEM_ECRA = 12       # do diálogo à borda do ecrã (o Material usa 40: não cabia)
MARGEM_DENTRO = 14     # do conteúdo à borda do diálogo


def lado_do_dia(largura_ecra) -> int:
    """Tamanho de cada dia para as 7 colunas caberem no ecrã (telemóveis de 320 px a PC)."""
    if not isinstance(largura_ecra, int | float) or largura_ecra <= 0:
        largura_ecra = 360
    livre = largura_ecra - 2 * MARGEM_ECRA - 2 * MARGEM_DENTRO - 6 * ESPACO
    return int(max(30, min(LADO_MAXIMO, livre // 7)))


def dias_com_favoritos(eventos, favoritos: set[int]) -> set[date]:
    """Os dias que têm pelo menos um evento guardado."""
    dias: set[date] = set()
    for ev in eventos:
        if ev.id not in favoritos:
            continue
        inicio = hora_local(ev.inicio).date()
        fim = hora_local(ev.fim).date() if ev.fim else inicio
        if fim < inicio:
            fim = inicio
        if (fim - inicio).days < MAX_DIAS_SEGUIDOS:
            dias.update(inicio + timedelta(days=n) for n in range((fim - inicio).days + 1))
        else:
            dias.update({inicio, fim})
    return dias


def semanas(ano: int, mes: int) -> list[list[date | None]]:
    """As semanas do mês, de segunda a domingo; None fora do mês."""
    return [[dia if dia.month == mes else None for dia in semana]
            for semana in calendar.Calendar(firstweekday=0).monthdatescalendar(ano, mes)]


class Calendario:
    """Diálogo do calendário. Ao confirmar, chama ao_escolher(inicio, fim)."""

    def __init__(self, app, ao_escolher):
        self.app = app
        self.ao_escolher = ao_escolher
        hoje = app.agora().date()
        self.primeiro = hoje
        self.ultimo = date(hoje.year + 1, hoje.month, min(hoje.day, 28))
        self.mes = (hoje.year, hoje.month)
        self.inicio: date | None = None
        self.fim: date | None = None
        self.lado = lado_do_dia(getattr(app.page, "width", None))
        self.grelha = ft.Column(spacing=ESPACO, tight=True)
        self.titulo_mes = ft.Text(size=16, weight=ft.FontWeight.W_600, no_wrap=True,
                                  max_lines=1)
        self.resumo = ft.Text(size=13)
        self.botao_ok = ft.TextButton(t("calendario_ok"), on_click=self._confirmar)
        self.dialogo = ft.AlertDialog(
            modal=False,
            inset_padding=ft.Padding.symmetric(horizontal=MARGEM_ECRA, vertical=24),
            content_padding=ft.Padding.only(left=MARGEM_DENTRO, right=MARGEM_DENTRO,
                                            top=MARGEM_DENTRO),
            content=ft.Container(ft.Column([
                ft.Row([
                    ft.IconButton(ft.Icons.CHEVRON_LEFT, on_click=lambda e: self.mudar_mes(-1)),
                    ft.Container(self.titulo_mes, expand=True, alignment=ft.Alignment.CENTER),
                    ft.IconButton(ft.Icons.CHEVRON_RIGHT, on_click=lambda e: self.mudar_mes(1)),
                ]),
                self.grelha,
                self.resumo,
            ], spacing=8, tight=True), width=self._largura()),
            actions=[ft.TextButton(t("calendario_cancelar"), on_click=self._fechar),
                     self.botao_ok],
        )

    # ------------------------------------------------------------------
    def _largura(self) -> int:
        return 7 * self.lado + 6 * ESPACO

    def abrir(self, atual: tuple[date, date] | None = None):
        # o ecrã pode ter rodado ou mudado de tamanho desde a última vez
        self.lado = lado_do_dia(getattr(self.app.page, "width", None))
        self.dialogo.content.width = self._largura()
        if atual:
            self.inicio, self.fim = atual
            self.mes = (atual[0].year, atual[0].month)
        self.desenhar()
        self.app.page.show_dialog(self.dialogo)

    def mudar_mes(self, passo: int):
        ano, mes = self.mes
        mes += passo
        if mes == 0:
            ano, mes = ano - 1, 12
        elif mes == 13:
            ano, mes = ano + 1, 1
        if (ano, mes) < (self.primeiro.year, self.primeiro.month) or \
                (ano, mes) > (self.ultimo.year, self.ultimo.month):
            return
        self.mes = (ano, mes)
        self.desenhar()
        self._atualizar()

    def tocar(self, dia: date):
        """1.º toque: início; 2.º toque: fim (se for antes do início, recomeça)."""
        if self.inicio is None or self.fim is not None or dia < self.inicio:
            self.inicio, self.fim = dia, None
        else:
            self.fim = dia
        self.desenhar()
        self._atualizar()

    def escolha(self) -> tuple[date, date] | None:
        if self.inicio is None:
            return None
        return self.inicio, self.fim or self.inicio

    # ------------------------------------------------------------------
    def desenhar(self):
        cfg = self.app.config
        ano, mes = self.mes
        self.titulo_mes.value = f"{i18n.mes(mes).capitalize()} {ano}"
        self.titulo_mes.color = cfg.cor_texto
        favoritos = dias_com_favoritos(self.app.eventos, self.app.favoritos.ids)
        cabecalho = ft.Row([ft.Container(ft.Text(i18n.dia_semana(n)[0].upper(), size=12,
                                                 color=cfg.cor_texto_2),
                                         width=self.lado, alignment=ft.Alignment.CENTER)
                            for n in range(7)], spacing=ESPACO)
        linhas = [cabecalho]
        for semana in semanas(ano, mes):
            linhas.append(ft.Row([self._dia(dia, favoritos) for dia in semana],
                                 spacing=ESPACO))
        self.grelha.controls = linhas
        escolha = self.escolha()
        self.resumo.value = (t("calendario_ajuda") if not escolha else
                             agenda.formatar_intervalo(*escolha))
        self.resumo.color = cfg.cor_texto_2
        self.botao_ok.disabled = escolha is None

    def _dia(self, dia: date | None, favoritos: set[date]) -> ft.Control:
        cfg = self.app.config
        if dia is None:
            return ft.Container(width=self.lado, height=self.lado)
        ativo = self.primeiro <= dia <= self.ultimo
        escolha = self.escolha()
        nas_pontas = escolha is not None and dia in escolha
        no_meio = escolha is not None and escolha[0] < dia < escolha[1]
        cor_texto = (cfg.cor_fundo if nas_pontas else
                     cfg.cor_texto if ativo else cfg.cor_texto_2)
        ponto = ft.Container(width=5, height=5, border_radius=3,
                             bgcolor=(cfg.cor_fundo if nas_pontas else cfg.cor_destaque)
                             if dia in favoritos else None)
        return ft.Container(
            ft.Column([ft.Text(str(dia.day), size=14 if self.lado >= 36 else 13,
                               color=cor_texto,
                               weight=ft.FontWeight.W_600 if nas_pontas else None),
                       ponto], spacing=1, tight=True,
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=self.lado, height=self.lado, alignment=ft.Alignment.CENTER,
            border_radius=theme.RAIO_PILULA if nas_pontas else 8,
            bgcolor=(cfg.cor_destaque if nas_pontas else
                     cfg.cor_superficie_2 if no_meio else None),
            on_click=(lambda e, d=dia: self.tocar(d)) if ativo else None,
            data=dia,
        )

    def _atualizar(self):
        try:
            self.dialogo.update()
        except Exception:  # ainda não está no ecrã (testes)
            pass

    def _fechar(self, e=None):
        try:
            self.app.page.pop_dialog()
        except Exception:
            pass

    def _confirmar(self, e=None):
        escolha = self.escolha()
        self._fechar()
        if escolha:
            self.ao_escolher(*escolha)
