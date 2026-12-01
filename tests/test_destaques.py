"""Destaques patrocinados: escolha dos eventos, leitura do Supabase e faixa na agenda."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import agenda
import i18n
from data import FonteDados
from tests.conftest import fazer_evento
from tests.test_views import AGORA, criar_app, textos

RAIZ = Path(__file__).resolve().parents[1]
BASE = datetime(2026, 11, 16, 0, 0, tzinfo=UTC)


def _eventos():
    return [
        fazer_evento(1, "Fado na Sé", BASE + timedelta(hours=21)),
        fazer_evento(2, "Peça Infantil", BASE + timedelta(days=4, hours=19), categoria="teatro"),
        fazer_evento(3, "Jazz", BASE + timedelta(days=9, hours=22)),
        fazer_evento(4, "Rock", BASE + timedelta(days=2, hours=22)),
        fazer_evento(5, "Já passou", BASE - timedelta(days=2)),
    ]


def test_escolhe_pela_ordem_sem_repetidos_nem_passados():
    escolhidos = agenda.escolher_destaques([3, 5, 3, 99, 1], _eventos(), AGORA)
    assert [e.id for e in escolhidos] == [3, 1]


def test_maximo_e_filtro_de_categoria():
    ids = [1, 2, 3, 4]
    assert len(agenda.escolher_destaques(ids, _eventos(), AGORA)) == agenda.MAX_DESTAQUES
    assert [e.id for e in agenda.escolher_destaques(ids, _eventos(), AGORA, "teatro")] == [2]


def test_ids_destaque_le_supabase_e_falha_em_silencio(config):
    cfg = replace(config, supabase_url="https://x.supabase.co", supabase_anon_key="anon")
    pedidos = []

    def http_get(url, cab):
        pedidos.append(url)
        return [{"evento_id": 3, "ordem": 0}, {"evento_id": "1", "ordem": 1}]

    assert FonteDados(cfg, http_get=http_get).ids_destaque() == [3, 1]
    assert "/rest/v1/destaques?" in pedidos[0] and "select=evento_id" in pedidos[0]

    def rebenta(url, cab):
        raise RuntimeError("sem rede ou sem tabela")

    assert FonteDados(cfg, http_get=rebenta).ids_destaque() == []
    sem = replace(config, supabase_url="", supabase_anon_key="")
    assert FonteDados(sem, http_get=http_get).ids_destaque() == []  # sem Supabase


def test_faixa_so_aparece_com_destaques(config):
    app, _ = criar_app(config, _eventos())
    assert "Em destaque" not in textos(app.ecra_agenda.lista)

    app.destaques = [3]
    app.ecra_agenda.atualizar()
    tudo = textos(app.ecra_agenda.lista)
    assert "Em destaque" in tudo and "Patrocinado" in tudo and "Jazz" in tudo


def test_faixa_escondida_na_pesquisa_e_pelo_interruptor(config):
    app, _ = criar_app(config, _eventos())
    app.destaques = [3]
    app.ecra_agenda.pesquisar("fado")
    assert "Em destaque" not in textos(app.ecra_agenda.lista)

    app.ecra_agenda.pesquisar("")
    app.config = replace(app.config, funcionalidades={"destaques": False})
    app.ecra_agenda.atualizar()
    assert "Em destaque" not in textos(app.ecra_agenda.lista)


def test_faixa_em_ingles(config):
    app, _ = criar_app(config, _eventos())
    i18n.definir("en")
    app.destaques = [1]
    app.ecra_agenda.atualizar()
    tudo = textos(app.ecra_agenda.lista)
    assert "Featured" in tudo and "Sponsored" in tudo


def test_sql_esconde_colunas_privadas():
    sql = (RAIZ / "supabase/09_destaques.sql").read_text(encoding="utf-8")
    assert "enable row level security" in sql
    assert "grant select (evento_id, inicio, fim, ordem) on destaques to anon" in sql
    concessao = sql.split("grant select (")[1].split(")")[0]
    for privada in ("cliente", "valor", "notas"):
        assert privada not in concessao


def test_termos_explicam_patrocinados():
    assert "Patrocinado" in (RAIZ / "docs/termos.md").read_text(encoding="utf-8")
    assert "Sponsored" in (RAIZ / "docs/terms.md").read_text(encoding="utf-8")
