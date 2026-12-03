"""Ecrã de arranque (bloco G, passo 26).

Mostrado logo que a app abre, enquanto os eventos são lidos. Usa o mesmo desenho
do ecrã de carregamento da página HTML (scripts/splash.py): o bloco com o C ao
centro, o ponto amarelo a dar a volta e a frase de abertura em letra grande.
Assim, a passagem da página para a app não se nota.
"""

import asyncio
import math

import flet as ft

import theme
from i18n import t

CAIXA = 156                      # o mesmo tamanho do desenho do site
# Na app: o ícone parado, do MESMO tamanho com que o Android 12+ o desenha no ecrã do
# sistema (assets/splash_android.png). O Android põe o desenho num círculo de 192 dp e o
# flet build encolhe-o até caber: lado = 192 / alcance radial do desenho (0,7235) = 265 dp.
# Se o logótipo mudar, recalcular (ver docs/PLAY_STORE.md, "Ecrã de arranque").
CAIXA_APP = 265
REVELAR_MS = 500                 # na app, o nome e a frase aparecem devagar por baixo do ícone
ESCALA = CAIXA / 132             # o site desenha numa caixa de 132 (de -6 a 126)
# Ponto amarelo (as mesmas medidas de PONTO em scripts/splash.py), na caixa de 120
PONTO_X, PONTO_Y, PONTO_R, CONTORNO = 86.67, 30.67, 9.33, 4
VOLTA_MS = 1200                  # a volta; a seguir fica parado no canto até à próxima
PAUSA_S = 0.4
# Na app o arranque é tão rápido que a frase nem se lê: fica pelo menos este tempo.
# No site não é preciso (o carregamento do browser já dá tempo de sobra).
TEMPO_MINIMO_APP_S = 2.5


def espera_que_falta(decorrido_s: float, e_site: bool) -> float:
    """Segundos que ainda faltam esperar no ecrã de arranque (0 no site)."""
    if e_site:
        return 0.0
    return max(0.0, TEMPO_MINIMO_APP_S - decorrido_s)


def _px(valor: float, escala: float = ESCALA) -> float:
    """Medida da caixa de 120 do site em píxeis deste ecrã."""
    return (valor + 6) * escala


def _frase(config) -> str:
    """A mesma 1.a frase do ecrã de carregamento do site, para a passagem não se notar."""
    frases = config.texto("frases_sobre")
    return frases[0] if frases else t("a_preparar")


def _ponto(config, caixa: float = CAIXA) -> ft.Container:
    """O ponto amarelo com o contorno da cor do fundo, numa camada que roda à volta do centro."""
    escala = caixa / 132
    raio = (PONTO_R + CONTORNO) * escala
    bola = ft.Container(
        width=2 * raio, height=2 * raio, border_radius=raio,
        bgcolor=config.cor_destaque,
        border=ft.Border.all(CONTORNO * escala, config.cor_fundo),
        left=_px(PONTO_X, escala) - raio, top=_px(PONTO_Y, escala) - raio,
    )
    return ft.Container(
        content=ft.Stack([bola], width=caixa, height=caixa),
        width=caixa, height=caixa,
        rotate=ft.Rotate(0, alignment=ft.Alignment.CENTER),
        animate_rotation=ft.Animation(VOLTA_MS, ft.AnimationCurve.EASE_IN_OUT),
    )


def construir(config, textos=None, na_app: bool = False) -> ft.View:
    """textos: a configuração de onde vem a frase. A app passa a de dentro da app (a mesma
    com que o site gerou o ecrã HTML), e não a remota guardada da visita anterior, que pode
    ainda ter a frase antiga: assim as duas frases são sempre iguais.

    na_app: no Android o ecrã anterior é o do sistema, com o ícone ao centro. Para a
    passagem não dar um salto, mostra o próprio ícone da app (icon.png), parado, do mesmo
    tamanho e exatamente ao centro do ecrã, com o nome e a frase por baixo. Sem animação:
    o ponto amarelo fica no canto superior direito, como no logótipo.
    No site mantém-se igual ao ecrã HTML (com o ponto a rodar)."""
    caixa = CAIXA_APP if na_app else CAIXA
    escala = caixa / 132
    raio_trilho = 39.6 * escala
    trilho = ft.Container(
        width=2 * raio_trilho, height=2 * raio_trilho, border_radius=raio_trilho,
        border=ft.Border.all(2 * escala, config.cor_superficie_2),
        left=caixa / 2 - raio_trilho, top=caixa / 2 - raio_trilho,
    )
    lado = 64 * escala
    bloco = ft.Image(src="marca.png", width=lado, height=lado,  # bloco com o C, sem o ponto
                     left=caixa / 2 - lado / 2, top=caixa / 2 - lado / 2)
    ponto = _ponto(config, caixa)
    marca = ft.Stack([trilho, bloco, ponto], width=caixa, height=caixa)
    if na_app:
        marca = ft.Image(src="icon.png", width=caixa, height=caixa)
    nome = theme.secundario(config, config.nome, 15, weight=ft.FontWeight.W_600,
                            text_align=ft.TextAlign.CENTER)
    frase = ft.Container(
        theme.titulo(config, _frase(textos or config), 26, text_align=ft.TextAlign.CENTER),
        width=420, padding=ft.Padding.symmetric(horizontal=24),
    )
    texto = None
    if na_app:
        # duas metades iguais à volta do bloco: o bloco fica no centro exato do ecrã,
        # como o ícone do Android, e o nome e a frase ficam na metade de baixo
        conteudo = ft.Column(
            [
                ft.Container(expand=True),
                marca,
                texto := ft.Container(
                    ft.Column([nome, frase], spacing=14,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    expand=True, alignment=ft.Alignment.TOP_CENTER,
                    padding=ft.Padding.only(top=14),
                    opacity=0, animate_opacity=REVELAR_MS,  # aparece depois, ver revelar()
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
            expand=True,
        )
    else:
        conteudo = ft.Column(
            [marca, nome, frase],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=14,
        )
    vista = ft.View(
        route="/arranque",
        bgcolor=config.cor_fundo,
        controls=[
            ft.Container(
                content=conteudo,
                expand=True,
                alignment=ft.Alignment.CENTER,
            )
        ],
        padding=0,
    )
    # para animar() (site): a camada que roda; para revelar() (app): o nome e a frase
    vista.data = texto if na_app else ponto
    return vista


async def revelar(pagina, vista: ft.View, atraso_s: float = 0.15) -> None:
    """Na app: o ecrã começa só com o ícone (igual ao do Android) e o nome e a frase
    aparecem devagar por baixo. Assim a passagem do ecrã do sistema para a app não se nota."""
    await asyncio.sleep(atraso_s)
    try:
        if vista in pagina.views:
            vista.data.opacity = 1
            vista.data.update()
    except Exception:
        pass


async def animar(pagina, vista: ft.View, voltas: int = 60) -> None:
    """Põe o ponto a dar voltas enquanto este ecrã estiver à vista (no máximo `voltas`).

    Para sozinho quando a agenda substitui o ecrã de arranque. Uma falha nunca chega
    ao resto da app: o ecrã fica apenas parado.
    """
    ponto = vista.data
    for _ in range(voltas):
        if vista not in pagina.views:
            return
        try:
            ponto.rotate.angle += 2 * math.pi
            ponto.update()
        except Exception:
            return
        await asyncio.sleep(VOLTA_MS / 1000 + PAUSA_S)
