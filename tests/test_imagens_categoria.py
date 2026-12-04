"""Imagem por categoria para os eventos que não trazem imagem da origem."""
import io
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import flet as ft

from scripts import imagens, seo
from tests.conftest import fazer_evento
from views.componentes import (
    CATEGORIAS_COM_IMAGEM,
    cartao_evento,
    imagem_categoria,
    imagem_evento,
    miniatura_evento,
)

RAIZ = Path(__file__).resolve().parents[1]
QUANDO = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)


def test_todas_as_categorias_tem_imagem():
    cfg = json.loads((RAIZ / "src/conf/config.json").read_text(encoding="utf-8"))
    for codigo in list(cfg["categorias"]) + list(CATEGORIAS_COM_IMAGEM):
        assert (RAIZ / "src/assets" / imagem_categoria(codigo)).exists(), codigo


def test_sem_imagem_usa_a_da_categoria(config):
    ev = fazer_evento(1, "Concerto", QUANDO, categoria="musica")
    img = imagem_evento(config, ev, 150)
    assert isinstance(img, ft.Image) and img.src == "categorias/musica.jpg"


def test_categoria_nova_usa_outro():
    assert imagem_categoria("comedia") == "categorias/outro.jpg"


def test_com_imagem_tenta_copia_depois_original_depois_categoria(config):
    cfg = replace(config, url_site="https://myowncity.net")
    ev = replace(fazer_evento(7, "Peça", QUANDO, categoria="teatro"),
                 imagem="https://x.pt/cartaz.jpg")
    caixa = imagem_evento(cfg, ev, 150)
    fundo, veu, frente = caixa.content.controls
    img = frente
    assert img.src == "https://myowncity.net/imagens/7.jpg"
    assert img.error_content.src == "https://x.pt/cartaz.jpg"
    assert img.error_content.error_content.src == "categorias/teatro.jpg"


def test_cartaz_aparece_inteiro_com_fundo_desfocado(config):
    """Feedback: os cartazes apareciam cortados. A imagem da frente usa CONTAIN (inteira)
    e o fundo é a mesma imagem, desfocada, a preencher as margens."""
    ev = replace(fazer_evento(8, "Filme", QUANDO, categoria="cinema"),
                 imagem="https://x.pt/poster.jpg")
    caixa = imagem_evento(config, ev, 300)
    assert caixa.height == 300
    fundo, veu, frente = caixa.content.controls
    assert frente.fit == ft.BoxFit.CONTAIN
    assert fundo.fit == ft.BoxFit.COVER and veu.blur is not None
    for camada in (fundo, veu, frente):  # todas a ocupar a caixa inteira
        assert (camada.left, camada.top, camada.right, camada.bottom) == (0, 0, 0, 0)


def test_sem_imagem_mostra_a_da_categoria_a_preencher(config):
    img = imagem_evento(config, fazer_evento(9, "Jogo", QUANDO, categoria="desporto"), 200)
    assert isinstance(img, ft.Image) and img.fit == ft.BoxFit.COVER


def test_miniatura_cartaz_ou_icone_da_categoria(config):
    sem = miniatura_evento(config, fazer_evento(1, "Jogo", QUANDO, categoria="desporto"))
    assert isinstance(sem.content, ft.Container) and isinstance(sem.content.content, ft.Icon)
    com = miniatura_evento(config, replace(fazer_evento(2, "Peça", QUANDO),
                                           imagem="https://x.pt/c.jpg"))
    assert isinstance(com.content, ft.Image)
    assert isinstance(com.content.error_content, (ft.Image, ft.Container))


def test_cartao_estreito_tem_miniatura_e_largo_tem_imagem_grande(config):
    from tests.test_views import criar_app

    app, _ = criar_app(config, [fazer_evento(1, "Concerto", QUANDO)])
    cartao = cartao_evento(app, fazer_evento(1, "Concerto", QUANDO), QUANDO.date())
    assert len(cartao.content.controls) == 1  # só a linha, com a miniatura à esquerda
    app.page.width = 1280
    cartao = cartao_evento(app, fazer_evento(1, "Concerto", QUANDO), QUANDO.date())
    assert len(cartao.content.controls) == 2  # imagem grande + linha
    from views.componentes import ALTURA_IMAGEM_GRELHA

    assert cartao.content.controls[0].height == ALTURA_IMAGEM_GRELHA


# ----- cópias das imagens no deploy -----
class _Resposta:
    def __init__(self, dados, tipo="image/png"):
        self.dados, self.headers = dados, {"Content-Type": tipo}

    def read(self, n=-1):
        return self.dados

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _png(largura=2000, altura=1000) -> bytes:
    from PIL import Image

    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), "#336699").save(saida, "PNG")
    return saida.getvalue()


def test_deploy_copia_e_reduz_imagens(tmp_path):
    from PIL import Image

    def abrir(pedido, timeout=0):
        if "falha" in pedido.full_url:
            raise OSError("sem rede")
        if "pagina" in pedido.full_url:
            return _Resposta(b"<html>", "text/html")
        return _Resposta(_png())

    eventos = [{"id": 1, "imagem": "https://a.pt/1.png"},
               {"id": 2, "imagem": "https://a.pt/falha.png"},
               {"id": 3, "imagem": "https://a.pt/pagina"},
               {"id": 4, "imagem": ""}]
    assert imagens.guardar(tmp_path, eventos, abrir) == 1
    copia = Image.open(tmp_path / "imagens" / "1.jpg")
    assert copia.format == "JPEG" and copia.width == imagens.LARGURA
    assert not (tmp_path / "imagens" / "2.jpg").exists()


def test_seo_usa_imagem_da_categoria():
    cfg = {"url_site": "https://myowncity.net"}
    assert seo._imagem(cfg, {"categoria": "cinema"}) == \
        "https://myowncity.net/categorias/cinema.jpg"
    assert seo._imagem(cfg, {"categoria": "comedia"}).endswith("/categorias/outro.jpg")
    assert seo._imagem(cfg, {"imagem": "https://x.pt/a.jpg"}) == "https://x.pt/a.jpg"


def test_gastronomia_e_categoria_da_app_e_do_scraper():
    from scraper.models import CATEGORIAS, SINONIMOS_CATEGORIAS

    cfg = json.loads((RAIZ / "src/conf/config.json").read_text(encoding="utf-8"))
    assert cfg["categorias"]["gastronomia"] == "Gastronomia"
    assert cfg["categorias_en"]["gastronomia"] == "Food & drink"
    assert list(cfg["categorias"])[-1] == "outro"  # "Outros" continua em último
    assert "gastronomia" in CATEGORIAS and SINONIMOS_CATEGORIAS["vinhos"] == "gastronomia"
    sql = (RAIZ / "supabase/08_gastronomia.sql").read_text(encoding="utf-8")
    assert "'gastronomia'" in sql
