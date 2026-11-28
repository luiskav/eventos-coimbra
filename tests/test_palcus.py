"""Ideias do Palcus: reportar um erro, filtro Grátis, sugestões do público e SEO."""

import io
import json
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import flet as ft
import pytest

import agenda
from scraper import folha
from tests.conftest import fazer_evento
from tests.test_views import criar_app, textos
from views import ecra_evento, ecra_sobre

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import seo  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


# ---------- ideia 3: reportar um erro ----------
def test_url_reportar_erro():
    ev = fazer_evento(id=42, titulo="Fado & Guitarra")
    url = agenda.url_reportar_erro(ev, "info@x.pt", "https://myowncity.net/")
    partes = urlparse(url)
    assert partes.scheme == "mailto" and partes.path == "info@x.pt"
    q = {k: v[0] for k, v in parse_qs(partes.query).items()}
    assert q["subject"] == "Erro no evento #42 – Fado & Guitarra"
    assert "https://myowncity.net/evento/42" in q["body"]
    assert "+" not in partes.query  # espaços como %20 (os clientes de email preferem)


def test_detalhe_tem_reportar_erro(config, eventos):
    app, _ = criar_app(replace(config, contacto="info@x.pt", url_site="https://s.pt"), eventos)
    coluna = ecra_evento.construir(app, eventos[0]).controls[0]
    botoes = [b for c in coluna.controls if isinstance(c, ft.Row) for b in c.controls
              if isinstance(b, ft.TextButton)]
    assert len(botoes) == 1 and botoes[0].url.startswith("mailto:info@x.pt?")
    assert "Reportar um erro" in textos(botoes[0])


def test_detalhe_sem_contacto_nao_tem_reportar(config, eventos):
    app, _ = criar_app(config, eventos)
    assert "Reportar um erro" not in " ".join(textos(ecra_evento.construir(app, eventos[0])
                                                     .controls[0]))


# ---------- ideia 2: filtro Grátis ----------
@pytest.mark.parametrize("preco, esperado", [
    ("Gratuito", True), ("Entrada livre", True), ("Grátis", True), ("0 €", True),
    ("0€", True), ("0,00 €", True), ("Entrada gratuita mediante reserva", True),
    ("0–3 €", False), ("5 €", False), ("10€", False), (None, False), ("", False),
])
def test_e_gratis(preco, esperado):
    assert agenda.e_gratis(replace(fazer_evento(), preco=preco)) is esperado


def test_filtrar_so_gratis():
    gratis = replace(fazer_evento(id=1), preco="Gratuito")
    pago = replace(fazer_evento(id=2), preco="8 €")
    agora = datetime(2026, 11, 21, 9, 0, tzinfo=UTC)
    assert agenda.filtrar([gratis, pago], "hoje", agora=agora, so_gratis=True) == [gratis]
    assert len(agenda.filtrar([gratis, pago], "hoje", agora=agora)) == 2


def test_pilula_gratis(config, eventos):
    app, _ = criar_app(config, eventos)
    ecra = app.ecra_agenda
    assert "Grátis" in textos(ecra.linha_categorias)
    ecra._alternar_gratis()
    assert ecra.so_gratis and ecra.eventos_visiveis() == [
        e for e in ecra.eventos_visiveis() if agenda.e_gratis(e)]
    ecra._alternar_gratis()
    assert not ecra.so_gratis


# ---------- ideia 1: sugestões do público ----------
FORM = (
    "Carimbo de data/hora,Nome do evento,Data de início,Hora de início,Data de fim,Local,"
    "Categoria,Preço,Link do evento,Descrição,O teu email (opcional),Publicar\n"
    "28/11/2026 10:00:00,Feira do Disco,06/12/2026,10:00:00,,Mercado D. Pedro V,Feiras,"
    "Entrada livre,https://ex.pt/feira,Vinil e CDs,a@b.pt,sim\n"
    "28/11/2026 11:00:00,Spam,07/12/2026,,,Algures,Outros,,,,,\n"
    "28/11/2026 12:00:00,Concerto X,08/12/2026,21:30:00,,Salão Brazil,Música,10 €,,,,não\n"
)


def test_sugestoes_so_entram_aprovadas():
    eventos, _ = folha.ler_folha(FORM, "https://myowncity.net/", exige_aprovacao=True)
    assert [e["titulo"] for e in eventos] == ["Feira do Disco"]
    ev = eventos[0]
    assert ev["inicio"] == "2026-12-06T10:00:00" and ev["preco"] == "Entrada livre"
    assert ev["categoria"] == "Feiras" and ev["url"] == "https://ex.pt/feira"


def test_sugestoes_sem_coluna_publicar_nao_le_nada():
    sem = "\n".join(",".join(linha.split(",")[:-1]) for linha in FORM.strip().splitlines())
    eventos, avisos = folha.ler_folha(sem, exige_aprovacao=True)
    assert eventos == [] and "Publicar" in avisos[0]


def test_sobre_usa_formulario_se_existir(config, eventos):
    app, _ = criar_app(replace(config, contacto="i@x.pt", url_sugerir="https://forms.gle/a"),
                       eventos)
    urls = []

    def visitar(c):
        if getattr(c, "url", None):
            urls.append(c.url)
        for nome in ("content", "controls"):
            filho = getattr(c, nome, None)
            for f in filho if isinstance(filho, list) else [filho] if filho else []:
                visitar(f)

    visitar(ecra_sobre.construir(app))
    assert "https://forms.gle/a" in urls and not any("Sugest" in unquote(u) for u in urls)


# ---------- ideia 4: site encontrável no Google ----------
CFG = {"nome": "My Own City", "cidade": "Coimbra", "slogan": "Tudo num só sítio",
       "url_site": "https://myowncity.net/", "dias_agenda": 30, "texto_sobre": "Agenda."}
EVENTOS = [
    {"id": 7, "titulo": "Jazz </script> no Largo", "inicio": "2026-12-05T21:30:00+00:00",
     "fim": None, "local": "Salão Brazil", "categoria": "musica", "preco": "8 €",
     "descricao": "Trio", "url": "https://ex.pt", "imagem": "https://ex.pt/i.jpg",
     "permanente": False},
    {"id": 9, "titulo": "Exposição", "inicio": "2026-10-01T10:00:00+00:00", "fim": None,
     "local": "CAPC", "categoria": "exposicao", "preco": None, "descricao": None,
     "url": "https://ex.pt", "imagem": None, "permanente": True},
]


def test_seo_gerar(tmp_path):
    index = (FIXTURES / "flet_index.html").read_text(encoding="utf-8")
    (tmp_path / "index.html").write_text(index, encoding="utf-8")
    seo.gerar(tmp_path, CFG, EVENTOS)

    novo = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert 'property="og:title"' in novo and 'href="agenda.html"' in novo
    assert novo.count('name="description"') == 1
    assert (tmp_path / "404.html").read_text(encoding="utf-8") == novo

    ev = (tmp_path / "evento" / "7.html").read_text(encoding="utf-8")
    assert "<title>Jazz &lt;/script&gt; no Largo — My Own City</title>" in ev
    assert 'content="https://ex.pt/i.jpg"' in ev
    assert "https://myowncity.net/evento/7" in ev and "</script> no" not in ev

    pagina = (tmp_path / "agenda.html").read_text(encoding="utf-8")
    assert 'href="evento/7"' in pagina and "Em exposição" in pagina
    dados = pagina.split('application/ld+json">')[1].split("</script>")[0]
    assert json.loads(dados)[0]["@type"] == "Event"

    mapa = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://myowncity.net/evento/9</loc>" in mapa
    assert "Sitemap: https://myowncity.net/sitemap.xml" in (tmp_path / "robots.txt").read_text()


def test_seo_sem_rede_publica_na_mesma(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<html><head><title>x</title></head><body></body>"
                                         "</html>", encoding="utf-8")
    monkeypatch.setattr(seo, "_segredos", lambda: {})
    feitos = seo.gerar(tmp_path, CFG)
    assert (tmp_path / "agenda.html").exists() and feitos


def test_buscar_eventos_usa_chave_anon():
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def abrir(pedido, timeout):
        pedidos.append(pedido)
        return Resposta(json.dumps(EVENTOS).encode())

    eventos = seo.buscar_eventos("https://p.supabase.co", "anon", 30,
                                 datetime(2026, 11, 28, tzinfo=UTC), abrir)
    assert len(eventos) == 2
    assert pedidos[0].get_header("Apikey") == "anon"
    assert "permanente.is.true" in unquote(pedidos[0].full_url)
