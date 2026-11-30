"""Imagem por categoria para os eventos que não trazem imagem da origem."""
import json
from datetime import UTC, datetime
from pathlib import Path

import flet as ft

from scripts import seo
from tests.conftest import fazer_evento
from views.componentes import CATEGORIAS_COM_IMAGEM, imagem_categoria, imagem_evento

RAIZ = Path(__file__).resolve().parents[1]
QUANDO = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)


def test_todas_as_categorias_tem_imagem():
    cfg = json.loads((RAIZ / "src/conf/config.json").read_text(encoding="utf-8"))
    for codigo in list(cfg["categorias"]) + list(CATEGORIAS_COM_IMAGEM):
        assert (RAIZ / "src/assets" / imagem_categoria(codigo)).exists(), codigo


def test_sem_imagem_usa_a_da_categoria():
    ev = fazer_evento(1, "Concerto", QUANDO, categoria="musica")
    img = imagem_evento(ev, 150)
    assert isinstance(img, ft.Image) and img.src == "categorias/musica.jpg"


def test_categoria_nova_usa_outro():
    assert imagem_categoria("comedia") == "categorias/outro.jpg"


def test_com_imagem_usa_a_da_origem_e_a_categoria_se_falhar():
    ev = fazer_evento(1, "Peça", QUANDO, categoria="teatro")
    ev = ev.__class__(**{**ev.__dict__, "imagem": "https://x.pt/cartaz.jpg"})
    img = imagem_evento(ev, 150)
    assert img.src == "https://x.pt/cartaz.jpg"
    assert img.error_content.src == "categorias/teatro.jpg"


def test_seo_usa_imagem_da_categoria():
    cfg = {"url_site": "https://myowncity.net"}
    assert seo._imagem(cfg, {"categoria": "cinema"}) == \
        "https://myowncity.net/categorias/cinema.jpg"
    assert seo._imagem(cfg, {"categoria": "comedia"}).endswith("/categorias/outro.jpg")
    assert seo._imagem(cfg, {"imagem": "https://x.pt/a.jpg"}) == "https://x.pt/a.jpg"
