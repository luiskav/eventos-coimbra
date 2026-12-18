"""Separador Sobre (Fase 5, tarefa 5.3; novo aspeto no bloco G; versão beta: partilha
da app, frases de apresentação e páginas legais)."""

import flet as ft

import theme
from i18n import t


def _cartao(cfg, controlos: list[ft.Control], **kw) -> ft.Container:
    return ft.Container(
        ft.Column(controlos, **{"spacing": 12, **kw}),
        bgcolor=cfg.cor_superficie, border_radius=theme.RAIO_CARTAO, padding=18,
    )


def _ligacao(cfg, icone, texto: str, url: str) -> ft.Control:
    """Linha de lista: ícone, texto e seta, que abre um endereço."""
    return ft.Container(
        ft.Row([ft.Icon(icone, size=20, color=cfg.cor_destaque),
                ft.Text(texto, size=15, color=cfg.cor_texto, expand=True),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=20, color=cfg.cor_texto_2)],
               spacing=12),
        url=url, padding=ft.Padding.symmetric(vertical=6), ink=True,
    )


def construir(app) -> ft.Control:
    cfg = app.config
    itens: list[ft.Control] = []
    if cfg.logotipo:
        itens.append(ft.Image(src=cfg.logotipo, width=96, height=96))
    itens += [
        theme.titulo(cfg, cfg.nome, 30, text_align=ft.TextAlign.CENTER),
        theme.destaque(cfg, cfg.texto("slogan"), 17, color=cfg.cor_destaque,
                       text_align=ft.TextAlign.CENTER),
        _cartao(cfg, [ft.Text(cfg.texto("texto_sobre"), size=15, color=cfg.cor_texto)] + [
            ft.Row([ft.Icon(ft.Icons.AUTO_AWESOME, size=16, color=cfg.cor_destaque),
                    theme.secundario(cfg, frase, 14, expand=True)], spacing=10)
            for frase in cfg.texto("frases_sobre")
        ]),
    ]
    if cfg.ativo("partilha"):  # partilhar a app: o melhor marketing é um amigo a mandar o link
        itens.append(ft.Row([
            theme.botao(cfg, t("partilhar_app"), ft.Icons.IOS_SHARE,
                        on_click=lambda e: app.pedir_partilha_app(), principal=True),
        ], alignment=ft.MainAxisAlignment.CENTER))

    if getattr(app, "notificacoes", None) is not None:  # só na app (Android)
        itens.append(_cartao(cfg, [ft.Row([
            ft.Icon(ft.Icons.NOTIFICATIONS_ACTIVE_OUTLINED, size=20, color=cfg.cor_destaque),
            ft.Column([
                ft.Text(t("lembretes_titulo"), size=15, color=cfg.cor_texto),
                theme.secundario(cfg, t("lembretes_ajuda"), 13),
            ], spacing=2, expand=True),
            ft.Switch(value=app.lembretes_ligados, active_color=cfg.cor_destaque,
                      on_change=lambda e: app.pedir_mudar_lembretes(bool(e.control.value))),
        ], spacing=12), ft.Row([
            ft.TextButton(t("lembretes_testar"), icon=ft.Icons.NOTIFICATIONS_OUTLINED,
                          on_click=lambda e: app.pedir_teste_lembretes()),
        ], alignment=ft.MainAxisAlignment.END)]))

    ligacoes: list[ft.Control] = []
    # formulário, se existir; senão, email
    if cfg.ativo("sugerir") and (cfg.url_sugerir or cfg.contacto):
        ligacoes.append(_ligacao(cfg, ft.Icons.ADD_CIRCLE_OUTLINE, t("sugerir"),
                                 cfg.url_sugerir
                                 or f"mailto:{cfg.contacto}?subject={t('sugerir_assunto')}"))
    if cfg.contacto:
        ligacoes.append(_ligacao(cfg, ft.Icons.MAIL_OUTLINE, t("contacto"),
                                 f"mailto:{cfg.contacto}"))
    if cfg.url_site:
        ligacoes += [
            _ligacao(cfg, ft.Icons.PRIVACY_TIP_OUTLINED, t("privacidade"),
                     cfg.url_pagina_idioma("privacidade")),
            _ligacao(cfg, ft.Icons.GAVEL, t("termos"), cfg.url_pagina_idioma("termos")),
        ]
    if ligacoes:
        itens.append(_cartao(cfg, ligacoes, spacing=4))

    itens += [
        theme.botao(cfg, t("atualizar"), ft.Icons.REFRESH,
                    on_click=lambda e: app.recarregar()),
        theme.secundario(cfg, t("versao", versao=cfg.versao or "—", n=len(app.eventos),
                                origem=app.dados.origem), 12,
                         text_align=ft.TextAlign.CENTER),
        theme.secundario(cfg, t("aviso_fonte"), 12,
                         italic=True, text_align=ft.TextAlign.CENTER),
    ]
    if cfg.marca:
        itens.append(theme.secundario(cfg, t("projeto_de", marca=cfg.marca), 12,
                                      text_align=ft.TextAlign.CENTER))
    if cfg.responsavel and cfg.responsavel != cfg.marca:
        # nome legal da empresa (a Apple e a Google verificam-no contra o D-U-N-S)
        itens.append(theme.secundario(cfg, cfg.responsavel, 11,
                                      text_align=ft.TextAlign.CENTER))
    return ft.Container(
        ft.Column(itens, spacing=16, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                  scroll=ft.ScrollMode.AUTO),
        padding=ft.Padding.only(left=20, right=20, top=24, bottom=24),
        expand=True,
    )
