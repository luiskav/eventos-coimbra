"""Ecrã de detalhe de um evento (Fase 3, tarefa 3.8; botões extra na Fase 4, tarefa 4.4;
novo aspeto no bloco G, passo 28)."""

import flet as ft

import agenda
import i18n
import spots
import subcategorias
import theme
from i18n import t
from models import Evento
from views.componentes import imagem_evento

ALTURA_IMAGEM = 300  # cartazes verticais precisam de altura para se lerem inteiros


def _linha(app, icone, texto: str) -> ft.Control:
    cfg = app.config
    return ft.Row(
        [ft.Container(ft.Icon(icone, size=18, color=cfg.cor_destaque),
                      width=36, height=36, bgcolor=cfg.cor_superficie_2, border_radius=10,
                      alignment=ft.Alignment.CENTER),
         ft.Text(texto, expand=True, selectable=True, size=15, color=cfg.cor_texto)],
        spacing=12,
    )


def _seguir_spot(app, evento: Evento) -> ft.Control:
    """Pílula por baixo do local: guarda o sítio em "Os meus spots"."""
    cfg = app.config
    nome = spots.nome_spot(evento.local)
    seguido = app.spots.contem(nome)
    return ft.Container(
        theme.pilula(cfg, t("a_seguir_spot") if seguido else t("seguir_spot"), seguido,
                     icone=ft.Icons.CHECK if seguido else ft.Icons.ADD_LOCATION_ALT_OUTLINED,
                     on_click=lambda e: app.pedir_alternar_spot(nome)),
        padding=ft.Padding.only(left=48),
    )


def construir(app, evento: Evento) -> ft.View:
    cfg = app.config
    hoje = app.agora().date()
    favorito = app.favoritos.contem(evento.id)  # FASE 4

    conteudo: list[ft.Control] = []
    if agenda.ja_passou(evento, app.agora()):  # link antigo: o evento continua visível
        conteudo.append(ft.Container(
            ft.Row([ft.Icon(ft.Icons.HISTORY, size=18, color=cfg.cor_fundo),
                    ft.Text(t("ja_aconteceu"), size=14, color=cfg.cor_fundo,
                            font_family=cfg.fonte_destaque)], spacing=8),
            bgcolor=cfg.cor_destaque, border_radius=12,
            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
        ))
    # Dentro de uma Row com expand: a caixa ocupa a largura toda e o cartaz aparece inteiro
    conteudo.append(ft.Row([ft.Container(
        imagem_evento(cfg, evento, ALTURA_IMAGEM), expand=True,
        border_radius=theme.RAIO_CARTAO, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )]))
    conteudo += [
        theme.etiqueta_categoria(cfg, evento.categoria, _subcategoria(evento)),
        theme.titulo(cfg, evento.titulo, 28, selectable=True),
        _linha(app, ft.Icons.CALENDAR_TODAY, agenda.quando(evento, hoje)),
        _linha(app, ft.Icons.PLACE, evento.local),
        _seguir_spot(app, evento),
    ]
    if evento.preco:
        conteudo.append(_linha(app, ft.Icons.EURO, evento.preco))
    if evento.descricao:
        conteudo.append(ft.Container(
            ft.Text(evento.descricao, selectable=True, size=15, color=cfg.cor_texto_2),
            padding=ft.Padding.only(top=4),
        ))

    bilheteira = agenda.e_bilheteira(evento.url)  # link de bilheteira: "Comprar bilhete"
    conteudo.append(theme.botao(
        cfg, t("comprar_bilhete") if bilheteira else t("ver_na_fonte"),
        ft.Icons.CONFIRMATION_NUMBER if bilheteira else ft.Icons.OPEN_IN_NEW,
        url=evento.url, principal=True,
        on_click=lambda e: app.contar(evento, "bilhetes" if bilheteira else "fonte")))
    # FASE 4: mapa, calendário e partilha
    conteudo.append(ft.Row(
        [
            theme.botao(cfg, t("mapa"), ft.Icons.MAP,
                        url=agenda.url_mapa(evento, cfg.cidade),
                        on_click=lambda e: app.contar(evento, "mapa")),
            theme.botao(cfg, t("calendario"), ft.Icons.EVENT_AVAILABLE,
                        url=agenda.url_calendario(evento, cfg.cidade),
                        on_click=lambda e: app.contar(evento, "calendario")),
        ] + ([
            theme.botao(cfg, t("partilhar"), ft.Icons.SHARE,
                        on_click=lambda e: app.pedir_partilha(evento)),
        ] if cfg.ativo("partilha") else []),
        wrap=True, spacing=8, run_spacing=8,
    ))
    conteudo.append(theme.secundario(cfg, t("confirma_fonte"), 12,
                                     italic=True))
    if cfg.contacto:  # ideia 3 do Palcus: quem usa a app ajuda a corrigir os dados
        conteudo.append(ft.Row([
            ft.TextButton(
                content=ft.Row([ft.Icon(ft.Icons.OUTLINED_FLAG, size=16, color=cfg.cor_texto_2),
                                ft.Text(t("reportar_erro"), size=13, color=cfg.cor_texto_2)],
                               spacing=6, tight=True),
                url=agenda.url_reportar_erro(evento, cfg.contacto, cfg.url_site),
            )
        ]))

    return ft.View(
        route=f"/evento/{evento.id}",
        bgcolor=cfg.cor_fundo,
        appbar=ft.AppBar(
            bgcolor=cfg.cor_fundo,
            force_material_transparency=True,
            title=theme.secundario(cfg, cfg.nome, 15),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.FAVORITE if favorito else ft.Icons.FAVORITE_BORDER,
                    icon_color=cfg.cor_destaque if favorito else cfg.cor_texto,
                    tooltip=t("favorito"),
                    on_click=lambda e: app.pedir_alternar_favorito(evento),
                )
            ],
        ),
        controls=[ft.Column(conteudo, spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)],
                # + a barra do sistema do Android, para o "Partilhar" não ficar por baixo dela
        padding=ft.Padding.only(left=20, right=20, bottom=24 + app.margem_sistema_baixo()),
    )


def _subcategoria(evento) -> str:
    """Nome da subcategoria para a etiqueta; "Outros" não acrescenta nada."""
    sub = evento.subcategoria
    if not subcategorias.valida(evento.categoria, sub) or sub == subcategorias.OUTROS:
        return ""
    return subcategorias.nome(evento.categoria, sub, i18n.idioma())
