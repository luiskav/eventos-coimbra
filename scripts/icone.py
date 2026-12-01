"""Gera todos os ficheiros do ícone da My Own City a partir de um só desenho.

O desenho: um bloco branco (o quarteirão) com o C de Coimbra recortado e o ponto
amarelo no canto, separado do bloco por um contorno da cor do fundo.

Uso (no computador, não no CI):
    pip install playwright && playwright install chromium
    python scripts/icone.py          # reescreve os PNG em src/assets, scripts e docs/loja

O ecrã de carregamento (scripts/splash.py e src/views/ecra_arranque.py) desenha o ponto
à parte, para o pôr a rodar: se mudares o ponto aqui, muda lá as medidas de PONTO.
"""

import math
import sys
from pathlib import Path

FUNDO, BRANCO, AMARELO = "#0A0A0A", "#F5F5F7", "#F9C441"

# Medidas num quadrado de 1024 x 1024
BLOCO = (272, 272, 480, 134)          # x, y, lado, raio dos cantos
LETRA = (512, 512, 128, 92, 40)       # centro x, centro y, raio, traço, meia abertura (graus)
PONTO = (712, 292, 70, 30)            # centro x, centro y, raio, contorno da cor do fundo


def _ponto_do_arco(angulo: float) -> tuple[float, float]:
    cx, cy, raio = LETRA[0], LETRA[1], LETRA[2]
    return (cx + raio * math.cos(math.radians(angulo)), cy - raio * math.sin(math.radians(angulo)))


def bloco() -> str:
    x, y, lado, raio = BLOCO
    (x1, y1), (x2, y2) = _ponto_do_arco(LETRA[4]), _ponto_do_arco(-LETRA[4])
    return (f'<rect x="{x}" y="{y}" width="{lado}" height="{lado}" rx="{raio}" fill="{BRANCO}"/>'
            f'<path d="M{x1:.1f} {y1:.1f} A{LETRA[2]} {LETRA[2]} 0 1 0 {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{FUNDO}" stroke-width="{LETRA[3]}" stroke-linecap="round"/>')


def ponto() -> str:
    cx, cy, raio, contorno = PONTO
    return (f'<circle cx="{cx}" cy="{cy}" r="{raio + contorno}" fill="{FUNDO}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{raio}" fill="{AMARELO}"/>')


def svg(caixa: tuple, corpo: str, fundo: bool = True, cantos: int = 0) -> str:
    vx, vy, vw, vh = caixa
    base = (f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" rx="{cantos}" fill="{FUNDO}"/>'
            if fundo else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx} {vy} {vw} {vh}" '
            f'width="100%" height="100%">{base}{corpo}</svg>')


ICONE = (0, 0, 1024, 1024)
SO_BLOCO = (BLOCO[0], BLOCO[1], BLOCO[2], BLOCO[2])   # o bloco sem o ponto, fundo transparente


def ficheiros() -> dict[str, tuple[int, int, str] | str]:
    completo = bloco() + ponto()
    return {
        "src/assets/icon.png": (1024, 1024, svg(ICONE, completo)),
        "src/assets/logo.png": (512, 512, svg(ICONE, completo, cantos=229)),
        "src/assets/favicon.png": (64, 64, svg(ICONE, completo, cantos=229)),
        "src/assets/icons/icon-192.png": (192, 192, svg(ICONE, completo)),
        "src/assets/icons/icon-512.png": (512, 512, svg(ICONE, completo)),
        "src/assets/icons/icon-maskable-192.png": (192, 192, svg(ICONE, completo)),
        "src/assets/icons/icon-maskable-512.png": (512, 512, svg(ICONE, completo)),
        "src/assets/icons/apple-touch-icon-192.png": (192, 192, svg(ICONE, completo)),
        "src/assets/marca.png": (384, 384, svg(SO_BLOCO, bloco(), fundo=False)),
        "scripts/marca_splash.png": (192, 192, svg(SO_BLOCO, bloco(), fundo=False)),
        "docs/loja/icone-512.png": (512, 512, svg(ICONE, completo)),
        "docs/loja/icone.svg": svg(ICONE, completo),  # em vetor, para cartazes
    }


def gerar(destino: Path) -> None:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        navegador = p.chromium.launch()
        for caminho, dados in ficheiros().items():
            alvo = destino / caminho
            alvo.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(dados, str):
                alvo.write_text(dados, encoding="utf-8")
                continue
            largura, altura, codigo = dados
            pagina = navegador.new_page(viewport={"width": largura, "height": altura})
            pagina.set_content('<html><body style="margin:0;background:transparent">'
                               f'<div style="width:{largura}px;height:{altura}px">{codigo}</div>'
                               "</body></html>")
            pagina.screenshot(path=str(alvo), omit_background=True)
            pagina.close()
            Image.open(alvo).convert("RGBA").save(alvo, optimize=True)  # PNG de 32 bits
        navegador.close()


if __name__ == "__main__":
    gerar(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
