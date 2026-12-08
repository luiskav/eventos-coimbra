"""A1: contadores anónimos por evento · A2: página myowncity.net/app."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import remoto
from config import carregar_config
from metricas import TIPOS, Metricas

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))


def _config(**extra):
    cfg = carregar_config()
    return replace(cfg, supabase_url="https://exemplo.supabase.co",
                   supabase_anon_key="chave-publica", **extra)


def test_pedido_so_com_evento_e_tipo_validos():
    m = Metricas(_config(), enviar=lambda *a: None)
    url, cabecalhos, corpo = m.pedido(42, "mapa")
    assert url == "https://exemplo.supabase.co/rest/v1/rpc/contar"
    assert cabecalhos["apikey"] == "chave-publica"
    assert json.loads(corpo) == {"p_evento": 42, "p_tipo": "mapa"}
    assert m.pedido(42, "outra_coisa") is None
    assert m.pedido(0, "mapa") is None
    assert m.pedido("42", "mapa") is None


def test_corpo_nao_tem_nada_sobre_a_pessoa():
    m = Metricas(_config(), enviar=lambda *a: None)
    for tipo in TIPOS:
        _, _, corpo = m.pedido(7, tipo)
        assert set(json.loads(corpo)) == {"p_evento", "p_tipo"}


def test_abrir_e_destaque_visto_contam_uma_vez_por_sessao():
    m = Metricas(_config(), enviar=lambda *a: None)
    assert m.pedido(5, "abrir") is not None
    assert m.pedido(5, "abrir") is None
    assert m.pedido(5, "destaque_visto") is not None
    assert m.pedido(5, "destaque_visto") is None
    # cliques contam sempre
    assert m.pedido(5, "fonte") is not None
    assert m.pedido(5, "fonte") is not None


def test_desligado_pela_configuracao_remota_ou_sem_supabase():
    cfg = _config()
    desligado = replace(cfg, funcionalidades={**cfg.funcionalidades, "metricas": False})
    assert Metricas(desligado, enviar=lambda *a: None).pedido(1, "abrir") is None
    sem_supabase = replace(cfg, supabase_url="", supabase_anon_key="")
    assert Metricas(sem_supabase, enviar=lambda *a: None).pedido(1, "abrir") is None


def test_falha_no_envio_nunca_parte_a_app():
    def rebenta(*_):
        raise OSError("sem rede")

    m = Metricas(_config(), enviar=rebenta)
    assert m.enviar_pedido(m.pedido(1, "mapa")) is False
    assert m.enviar_pedido(None) is False


def test_interruptores_novos_aceites_na_configuracao_remota():
    cfg = carregar_config()
    novo, ignorados = remoto.aplicar(cfg, {"funcionalidades": {"metricas": False,
                                                               "app_android": False}})
    assert not ignorados
    assert not novo.ativo("metricas") and not novo.ativo("app_android")
    assert cfg.funcionalidades.get("app_android") is True  # ligado: app aprovada (7 dez 2026)


def test_sql_so_deixa_somar():
    sql = (RAIZ / "supabase" / "10_metricas.sql").read_text(encoding="utf-8")
    assert "security definer" in sql
    assert "revoke all on metricas from anon, authenticated" in sql
    assert "grant execute on function contar(bigint, text) to anon" in sql
    for tipo in TIPOS:
        assert f"'{tipo}'" in sql


def test_pagina_app(tmp_path):
    import pagina_app

    pagina = pagina_app.gerar(tmp_path).read_text(encoding="utf-8")
    assert pagina_app.URL_PLAY in pagina
    assert "app_android === true" in pagina      # só manda para a loja depois de ligado
    assert "<svg" in pagina                      # QR code embutido
    assert "/config-remoto.json" in pagina


def test_imagem_de_partilha_e_a_nova_1200x630(tmp_path):
    """Feedback: no Facebook aparecia o ícone antigo. O site e a página /app usam uma
    imagem própria 1200×630 (partilha.jpg), com o logótipo novo."""
    import pagina_app
    import seo
    from PIL import Image

    imagem = RAIZ / "src" / "assets" / seo.IMAGEM_PARTILHA
    assert Image.open(imagem).size == seo.IMAGEM_PARTILHA_MEDIDAS
    meta = seo._meta_og({"nome": "My Own City", "url_site": "https://myowncity.net"},
                        "t", "d", "https://myowncity.net/")
    assert 'property="og:image" content="https://myowncity.net/partilha.jpg"' in meta
    assert 'og:image:width" content="1200"' in meta
    assert "/partilha.jpg" in pagina_app.gerar(tmp_path).read_text(encoding="utf-8")
