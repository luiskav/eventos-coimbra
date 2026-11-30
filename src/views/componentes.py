"""Peças de interface reutilizadas por vários ecrãs (Fase 3, tarefa 3.6; bloco G, 26 e 28)."""

from datetime import date, datetime

import flet as ft

import agenda
import i18n
import theme
from i18n import t
from models import Evento


def cabecalho_dia(app, dia: date | None, hoje: date) -> ft.Control:
    """dia None = grupo final "A decorrer" (exposições, feiras) da vista Tudo."""
    cfg = app.config
    texto = agenda.formatar_dia(dia, hoje) if dia else t("a_decorrer")
    return ft.Container(
        content=theme.destaque(cfg, texto, 17),
        padding=ft.Padding.only(left=20, top=22, bottom=8),
    )


def _data_em_bloco(app, evento: Evento, hoje: date | None = None) -> ft.Control:
    """Quadrado com o dia em grande e o mês por baixo (ex.: 21 / NOV).
    O que já está a decorrer mostra o último dia (ex.: 31 / ATÉ DEZ)."""
    cfg = app.config
    local = agenda.hora_local(evento.inicio)
    prefixo = ""
    if hoje and agenda.a_decorrer(evento, hoje) and evento.fim and not evento.permanente:
        local, prefixo = agenda.hora_local(evento.fim), t("ate_bloco")
    elif hoje and agenda.a_decorrer(evento, hoje):
        local = datetime.combine(hoje, local.time())
    return ft.Container(
        content=ft.Column(
            [ft.Text(str(local.day), size=22, font_family=cfg.fonte_titulos,
                     color=cfg.cor_texto),
             ft.Text(prefixo + i18n.mes(local.month)[:3].upper(), size=11,
                     font_family=cfg.fonte_destaque, color=cfg.cor_destaque)],
            spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        width=56, height=60, bgcolor=cfg.cor_superficie_2, border_radius=14,
    )


# Imagem por categoria (feita para a app, sem direitos de terceiros) para os eventos
# que não trazem imagem da origem. Categoria sem imagem própria (ex.: uma nova vinda
# da configuração remota) usa a de "outro".
CATEGORIAS_COM_IMAGEM = ("musica", "teatro", "exposicao", "desporto", "academico",
                         "familia", "feira", "cinema", "outro")


def imagem_categoria(categoria: str) -> str:
    codigo = categoria if categoria in CATEGORIAS_COM_IMAGEM else "outro"
    return f"categorias/{codigo}.jpg"


def imagem_evento(evento: Evento, altura: int) -> ft.Control:
    """A imagem da origem; se não houver ou falhar a carregar, a da categoria."""
    reserva = ft.Image(src=imagem_categoria(evento.categoria), height=altura,
                       fit=ft.BoxFit.COVER)
    if not evento.imagem:
        return reserva
    return ft.Image(src=evento.imagem, height=altura, fit=ft.BoxFit.COVER,
                    error_content=reserva)


def cartao_evento(app, evento: Evento, hoje: date, mostrar_dia: bool = False) -> ft.Control:
    cfg = app.config
    linha = agenda.resumo(evento, hoje) if mostrar_dia else (
        f"{agenda.formatar_hora(evento)} · {evento.local}"
    )
    favorito = app.favoritos.contem(evento.id)  # FASE 4

    corpo = ft.Row(
        [
            _data_em_bloco(app, evento, hoje),
            ft.Column(
                [
                    theme.etiqueta_categoria(cfg, evento.categoria),
                    theme.destaque(cfg, evento.titulo, 16, max_lines=2,
                                   overflow=ft.TextOverflow.ELLIPSIS),
                    theme.secundario(cfg, linha, 13, max_lines=1,
                                     overflow=ft.TextOverflow.ELLIPSIS),
                ],
                spacing=6, expand=True,
            ),
            # FASE 4: coração para guardar nos favoritos
            ft.IconButton(
                icon=ft.Icons.FAVORITE if favorito else ft.Icons.FAVORITE_BORDER,
                icon_color=cfg.cor_destaque if favorito else cfg.cor_texto_2,
                tooltip=t("remover_favorito") if favorito else t("guardar_favorito"),
                on_click=lambda e: app.pedir_alternar_favorito(evento),
            ),
        ],
        spacing=14, vertical_alignment=ft.CrossAxisAlignment.START,
    )

    partes: list[ft.Control] = [imagem_evento(evento, 150)]
    partes.append(ft.Container(corpo, padding=ft.Padding.only(left=14, top=14, right=4,
                                                               bottom=14)))
    return ft.Container(
        content=ft.Column(partes, spacing=0),
        bgcolor=cfg.cor_superficie,
        border_radius=theme.RAIO_CARTAO,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        margin=ft.Margin.symmetric(horizontal=16, vertical=6),
        on_click=lambda e: app.abrir_evento(evento),
        ink=True,
    )


# Larguras: telemóvel = 1 cartão por linha (como sempre); a partir de 768 px (tablet,
# janela pequena) = 2; a partir de 992 px (portátil, PC) = 3; ecrãs muito largos = 4.
COLUNAS_GRELHA = {"xs": 12, "md": 6, "lg": 4, "xxl": 3}


def grelha(cartoes: list[ft.Control]) -> ft.Control:
    """Põe os cartões lado a lado quando o ecrã é largo (no PC ocupavam a página toda)."""
    for cartao in cartoes:
        cartao.col = COLUNAS_GRELHA
        cartao.margin = ft.Margin.symmetric(horizontal=8, vertical=6)
    return ft.Container(
        content=ft.ResponsiveRow(cartoes, spacing=0, run_spacing=0,
                                 vertical_alignment=ft.CrossAxisAlignment.START),
        padding=ft.Padding.symmetric(horizontal=8),
    )


def cartao_esqueleto(app) -> ft.Control:
    """Cartão cinzento mostrado enquanto os eventos chegam (passo 26)."""
    cfg = app.config

    def barra(largura, altura=12):
        return ft.Container(width=largura, height=altura, bgcolor=cfg.cor_superficie_2,
                            border_radius=6)

    return ft.Container(
        content=ft.Row(
            [ft.Container(width=56, height=60, bgcolor=cfg.cor_superficie_2,
                          border_radius=14),
             ft.Column([barra(70, 10), barra(200, 14), barra(140, 10)], spacing=10)],
            spacing=14,
        ),
        bgcolor=cfg.cor_superficie, border_radius=theme.RAIO_CARTAO, padding=14,
        margin=ft.Margin.symmetric(horizontal=16, vertical=6),
        opacity=0.7,
    )


def mensagem_vazia(app, texto: str, icone=ft.Icons.EVENT_BUSY) -> ft.Control:
    cfg = app.config
    return ft.Container(
        content=ft.Column(
            [ft.Icon(icone, size=44, color=cfg.cor_texto_2),
             theme.secundario(cfg, texto, 15, text_align=ft.TextAlign.CENTER)],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12,
        ),
        padding=48,
        alignment=ft.Alignment.CENTER,
    )
