"""Ícone novo (bloco com C e ponto amarelo) e ecrã de abertura com o ponto a rodar."""

import asyncio
import math
from pathlib import Path

from PIL import Image

from scripts import icone, splash
from tests.test_views import AGORA, criar_app, textos
from views import ecra_arranque

RAIZ = Path(__file__).resolve().parents[1]


def test_ficheiros_do_icone_existem_com_o_tamanho_certo():
    for caminho, dados in icone.ficheiros().items():
        if isinstance(dados, str):
            assert (RAIZ / caminho).read_text(encoding="utf-8").startswith("<svg")
            continue
        largura, altura, _ = dados
        imagem = Image.open(RAIZ / caminho)
        assert imagem.size == (largura, altura) and imagem.mode == "RGBA", caminho


def test_icone_tem_o_amarelo_no_canto_e_nao_o_m_antigo():
    imagem = Image.open(RAIZ / "src/assets/icon.png").convert("RGB")
    vermelho, verde, azul = imagem.getpixel((712, 292))          # centro do ponto
    assert vermelho > 230 and 180 < verde < 210 and azul < 90     # #F9C441
    assert imagem.getpixel((330, 512))[0] > 230                    # bloco branco


def test_splash_desenha_o_ponto_a_rodar_e_a_frase_grande():
    html = splash.ecra({**splash._cores(), "frases": ["Quem é que disse?"]})
    estilo = splash.estilo(splash._cores())
    assert 'class="ec-orbita"' in html and "Quem é que disse?" in html
    assert "ec-orbita" in estilo and "clamp(22px" in estilo
    assert "prefers-reduced-motion" in estilo


def test_arranque_tem_a_mesma_frase_e_o_ponto(config):
    from dataclasses import replace
    cfg = replace(config, frases_sobre=["Quem é que disse que não se passa nada em COIMBRA?"])
    vista = ecra_arranque.construir(cfg)
    assert "Quem é que disse que não se passa nada em COIMBRA?" in textos(vista.controls[0])
    assert vista.data.rotate.angle == 0


def test_animar_roda_e_para(config):
    vista = ecra_arranque.construir(config)
    rodadas = []

    class Pagina:
        views = [vista]

    vista.data.update = lambda: (rodadas.append(vista.data.rotate.angle),
                                 Pagina.views.clear())  # depois da 1.a volta, o ecrã sai
    asyncio.run(ecra_arranque.animar(Pagina, vista, voltas=5))
    assert rodadas == [2 * math.pi]


def test_arranque_usa_a_frase_do_site_e_nao_a_remota_antiga(config):
    """A frase vem da configuração de dentro da app (a mesma do ecrã HTML do site),
    mesmo que a cópia remota da visita anterior ainda tenha a frase antiga."""
    from dataclasses import replace
    base = replace(config, frases_sobre=["Frase nova"])
    remota_antiga = replace(config, frases_sobre=["Frase antiga"])
    tudo = textos(ecra_arranque.construir(remota_antiga, textos=base).controls[0])
    assert "Frase nova" in tudo and "Frase antiga" not in tudo


def test_site_diz_que_e_portugues_e_nao_pede_traducao():
    html = (RAIZ / "tests/fixtures/flet_index.html").read_text(encoding="utf-8")
    novo, _ = splash.aplicar(html)
    assert '<html lang="pt-PT" translate="no">' in novo
    assert '<meta name="google" content="notranslate">' in novo
    assert splash.sem_traducao(novo) == novo  # aplicar duas vezes não duplica nada


def test_imagem_ocupa_a_largura_toda_do_cartao(config, eventos):
    import flet as ft

    from views.componentes import cartao_evento
    app, _ = criar_app(config, eventos)
    app.ecra_largo = lambda: True
    cartao = cartao_evento(app, eventos[0], AGORA.date())
    assert cartao.content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH


def test_arranque_espera_um_minimo_so_na_app():
    from views import ecra_arranque as ea

    assert ea.espera_que_falta(0.0, e_site=False) == ea.TEMPO_MINIMO_APP_S
    assert ea.espera_que_falta(0.5, e_site=False) == ea.TEMPO_MINIMO_APP_S - 0.5
    assert ea.espera_que_falta(5.0, e_site=False) == 0.0
    assert ea.espera_que_falta(0.0, e_site=True) == 0.0


def test_arranque_na_app_bloco_grande_e_ao_centro():
    """No Android o bloco fica do tamanho do ícone do sistema e no centro exato do ecrã,
    para a passagem do ecrã do Android para a app não dar um salto."""
    from config import carregar_config
    from views import ecra_arranque as ea

    config = carregar_config()
    site = ea.construir(config).controls[0].content
    app = ea.construir(config, na_app=True).controls[0].content
    assert site.controls[0].width == ea.CAIXA
    topo, marca, baixo = app.controls
    assert marca.width == ea.CAIXA_APP > ea.CAIXA
    assert marca.src == "icon.png"  # o ícone parado, com o ponto no canto como no logótipo
    assert topo.expand and baixo.expand  # metades iguais: o bloco fica a meio
    assert baixo.opacity == 0  # o nome e a frase só aparecem depois (revelar)


def test_tamanho_do_icone_na_app_igual_ao_do_ecra_do_android():
    """O Android 12+ desenha o splash_android.png num círculo de 192 dp, encolhido até o
    desenho caber (flet build). A app tem de mostrar o ícone exatamente desse tamanho."""
    from pathlib import Path

    from PIL import Image

    from views import ecra_arranque as ea

    try:
        from flet_platform_assets._imaging import radial_extent
    except ImportError:  # pragma: no cover - só existe com o flet build instalado
        import pytest
        pytest.skip("flet_platform_assets não instalado")
    raiz = Path(__file__).resolve().parent.parent / "src" / "assets"
    alcance = radial_extent(Image.open(raiz / "splash_android.png"))
    assert alcance is not None  # fundo transparente: o Android mostra o logótipo inteiro
    assert abs(192 / alcance - ea.CAIXA_APP) < 1.5


def test_revelar_mostra_o_texto():
    import asyncio

    from config import carregar_config
    from views import ecra_arranque as ea

    vista = ea.construir(carregar_config(), na_app=True)

    class Pagina:
        views = [vista]

    vista.data.update = lambda: None
    asyncio.run(ea.revelar(Pagina(), vista, atraso_s=0))
    assert vista.data.opacity == 1
