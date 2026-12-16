"""Separador "Os meus spots": locais favoritos e os próximos eventos de cada um."""

import flet as ft

import spots
import theme
from i18n import t
from views.componentes import cartao_evento, grelha, mensagem_vazia

POR_SPOT = 3  # eventos visíveis por spot antes do "Ver mais"


def _cabecalho_spot(app, nome: str, total: int, novos: int = 0) -> ft.Control:
    cfg = app.config
    linha: list[ft.Control] = [theme.secundario(cfg, t("spot_eventos", n=total) if total
                                                else t("spot_sem_eventos"), 13)]
    if novos:  # eventos que apareceram desde a última visita
        linha.append(ft.Container(
            ft.Text(t("spot_novo") if novos == 1 else t("spot_novos", n=novos), size=12,
                    color=cfg.cor_fundo, weight=ft.FontWeight.W_600),
            bgcolor=cfg.cor_destaque, border_radius=999,
            padding=ft.Padding.symmetric(horizontal=8, vertical=1)))
    return ft.Container(
        ft.Row([
            ft.Icon(ft.Icons.PLACE, size=20, color=cfg.cor_destaque),
            ft.Column([
                theme.destaque(cfg, nome, 17),
                ft.Row(linha, spacing=8),
            ], spacing=0, expand=True),
            ft.IconButton(ft.Icons.CLOSE, icon_size=18, icon_color=cfg.cor_texto_2,
                          tooltip=t("deixar_spot"),
                          on_click=lambda e: app.pedir_alternar_spot(nome)),
        ], spacing=10),
        padding=ft.Padding.only(left=20, right=8, top=16, bottom=2),
    )


def _sugestoes(app, guardados: list[str]) -> list[ft.Control]:
    cfg = app.config
    lista = spots.sugestoes(app.eventos, guardados)
    if not lista:
        return []
    return [
        ft.Container(theme.destaque(cfg, t("spots_sugeridos"), 17),
                     padding=ft.Padding.only(left=20, right=20, top=24, bottom=4)),
        ft.Container(theme.secundario(cfg, t("spots_sugeridos_ajuda"), 13),
                     padding=ft.Padding.only(left=20, right=20, bottom=8)),
        ft.Container(
            ft.Row([theme.pilula(cfg, f"{nome} · {n}", False, icone=ft.Icons.ADD,
                                 on_click=lambda e, nome=nome: app.pedir_alternar_spot(nome))
                    for nome, n in lista], wrap=True, spacing=8, run_spacing=8),
            padding=ft.Padding.symmetric(horizontal=20),
        ),
    ]


def construir(app) -> ft.Control:
    cfg = app.config
    hoje = app.agora().date()
    guardados = list(app.spots.nomes)
    controlos: list[ft.Control] = [ft.Container(
        theme.titulo(cfg, t("spots_titulo"), 32),
        padding=ft.Padding.only(left=20, right=20, top=12, bottom=4),
    )]
    if not guardados:
        controlos.append(mensagem_vazia(app, t("spots_vazio"), ft.Icons.PLACE_OUTLINED))
    for nome in guardados:
        eventos = spots.eventos_do_spot(app.eventos, nome)
        controlos.append(_cabecalho_spot(app, nome, len(eventos), app.novos_no_spot(nome)))
        aberto = nome in app.spots_abertos
        visiveis = eventos if aberto else eventos[:POR_SPOT]
        if visiveis:
            controlos.append(grelha([cartao_evento(app, ev, hoje, mostrar_dia=True)
                                     for ev in visiveis]))
        if len(eventos) > POR_SPOT:
            controlos.append(ft.Container(
                ft.TextButton(
                    content=ft.Text(t("ver_menos") if aberto
                                    else t("ver_todos_spot", n=len(eventos)),
                                    color=cfg.cor_destaque, font_family=cfg.fonte_destaque),
                    on_click=lambda e, nome=nome: app.abrir_fechar_spot(nome)),
                padding=ft.Padding.only(left=12),
            ))
    controlos += _sugestoes(app, guardados)
    return ft.ListView(controlos, expand=True, padding=ft.Padding.only(bottom=24))
