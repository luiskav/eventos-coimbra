"""Site de teste do branch dev (scripts/ambiente_dev.py)."""

from scripts import ambiente_dev

PAGINA = (
    "<html><head><title>My Own City</title>"
    '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
    "data-cf-beacon='{}'></script>\n</head><body><p>app</p></body></html>"
)


def test_pagina_fica_marcada_sem_estatisticas_e_sem_indexacao():
    novo = ambiente_dev.adaptar_html(PAGINA, com_faixa=True)
    assert "cloudflareinsights" not in novo
    assert ambiente_dev.NOINDEX in novo
    assert "<title>[TESTE] My Own City</title>" in novo
    assert "AMBIENTE DE TESTE" in novo


def test_correr_duas_vezes_nao_duplica():
    uma = ambiente_dev.adaptar_html(PAGINA, com_faixa=True)
    duas = ambiente_dev.adaptar_html(uma, com_faixa=True)
    assert uma == duas
    assert duas.count("AMBIENTE DE TESTE") == 1
    assert duas.count("[TESTE]") == 1


def test_pasta_do_site(tmp_path):
    (tmp_path / "index.html").write_text(PAGINA, encoding="utf-8")
    (tmp_path / "evento").mkdir()
    (tmp_path / "evento" / "1.html").write_text(PAGINA, encoding="utf-8")
    (tmp_path / "CNAME").write_text("myowncity.net\n", encoding="utf-8")
    (tmp_path / "sitemap.xml").write_text("<urlset/>", encoding="utf-8")
    (tmp_path / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")

    ambiente_dev.aplicar(tmp_path)

    # nunca pode ficar com o domínio oficial: roubava o myowncity.net ao site real
    assert (tmp_path / "CNAME").read_text(encoding="utf-8").strip() == "dev.myowncity.net"
    assert not (tmp_path / "sitemap.xml").exists()
    assert "Disallow: /" in (tmp_path / "robots.txt").read_text(encoding="utf-8")
    evento = (tmp_path / "evento" / "1.html").read_text(encoding="utf-8")
    assert ambiente_dev.NOINDEX in evento and "AMBIENTE DE TESTE" not in evento
    assert "AMBIENTE DE TESTE" in (tmp_path / "index.html").read_text(encoding="utf-8")
