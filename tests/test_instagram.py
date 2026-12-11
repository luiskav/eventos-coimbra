import json
from datetime import UTC, datetime

import httpx

from scraper import instagram, run


def test_conta_limpa_aceita_arroba_link_e_nome():
    assert instagram.conta_limpa("@salao_brazil") == "salao_brazil"
    assert instagram.conta_limpa("https://www.instagram.com/salao_brazil/?hl=pt") == "salao_brazil"
    assert instagram.conta_limpa(" tagv.coimbra ") == "tagv.coimbra"
    assert instagram.conta_limpa("não é uma conta") == ""


def test_ler_contas_ignora_pausas_repetidas_e_invalidas():
    csv = ("Conta,Nome,Local,Categoria,Ativa,Notas\n"
           "@salao_brazil,Salão Brazil,Salão Brazil,Música,,\n"
           "salao_brazil,Outra vez,,,sim,\n"
           "pausada,,,,não,\n"
           "??,,,,,\n"
           ",,,,,\n")
    contas, ignoradas = instagram.ler_contas(csv)
    assert [c["conta"] for c in contas] == ["salao_brazil"]
    assert contas[0]["categoria"] == "musica" and contas[0]["local"] == "Salão Brazil"
    assert len(ignoradas) == 2  # repetida e inválida; a pausada não é um erro


def test_ler_contas_sem_coluna_conta():
    assert instagram.ler_contas("Nome\nx\n") == ([], ["falta a coluna Conta"])


def test_texto_so_com_publicacoes_recentes_e_com_data():
    agora = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    posts = [{"caption": "Sábado 22h Stone Dead", "permalink": "https://i/p/1",
              "timestamp": "2026-12-03T11:13:05+0000"},
             {"caption": "Antiga", "permalink": "https://i/p/2",
              "timestamp": "2026-10-01T11:13:05+0000"},
             {"caption": None, "permalink": "https://i/p/3",
              "timestamp": "2026-12-10T11:13:05+0000"}]
    texto = instagram.texto_publicacoes(posts, agora)
    assert "Publicação de 2026-12-03 [link: https://i/p/1]" in texto
    assert "Antiga" not in texto and "p/3" not in texto


def test_publicacoes_pede_business_discovery_e_esconde_o_token_nos_erros():
    pedidos = []

    def responder(pedido):
        pedidos.append(pedido)
        if "conta_pessoal" in str(pedido.url):
            return httpx.Response(400, json={"error": {"message": "Invalid user id"}})
        return httpx.Response(200, json={"business_discovery": {"media": {"data": [
            {"caption": "x", "permalink": "p", "timestamp": "t"}]}}})

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    posts = instagram.publicacoes(cliente, "178", "SEGREDO", "salao_brazil")
    assert posts == [{"caption": "x", "permalink": "p", "timestamp": "t"}]
    assert "business_discovery.username(salao_brazil)" in pedidos[0].url.params["fields"]
    try:
        instagram.publicacoes(cliente, "178", "SEGREDO", "conta_pessoal")
        raise AssertionError("devia dar erro")
    except instagram.ErroInstagram as erro:
        assert "Invalid user id" in str(erro) and "SEGREDO" not in str(erro)


def test_nota_da_conta_inclui_local_e_regra_extra():
    nota = instagram.nota_da_conta({"conta": "salao_brazil", "nome": "Salão Brazil",
                                    "local": "Salão Brazil", "nota": "só concertos"})
    assert "@salao_brazil (Salão Brazil)" in nota
    assert 'o local é "Salão Brazil"' in nota and nota.endswith("só concertos")


def test_fonte_instagram_em_ensaio_offline(capsys):
    fonte = {"id": "instagram", "nome": "Instagram", "tipo": "instagram",
             "ig_id": "178", "categoria": "outro"}
    registo = run.processar_fonte(fonte, "Coimbra", ensaio=True, offline=True)
    saida = capsys.readouterr().out
    assert registo["encontrados"] == 1 and registo["validos"] == 1
    assert "@salao_brazil: 2 publicações, 1 recentes" in saida
    assert "Stone Dead + Belaflor @ Salão Brazil" in saida


def test_fonte_instagram_exige_token_fora_do_ensaio(monkeypatch):
    monkeypatch.delenv("META_TOKEN", raising=False)
    monkeypatch.setattr(run, "_csv_da_folha", lambda *a, **k: "Conta\nsalao_brazil\n")
    fonte = {"id": "instagram", "nome": "Instagram", "tipo": "instagram", "ig_id": "178"}
    try:
        run.ler_fonte_instagram(fonte, "Coimbra", False, False, None,
                                datetime(2026, 12, 11, tzinfo=UTC))
        raise AssertionError("devia dar erro")
    except run.fetch.ErroRecolha as erro:
        assert "META_TOKEN" in str(erro)


def test_instagram_esta_no_fontes_yaml():
    _, fontes = run.carregar_fontes(run.FONTES_PADRAO)
    ig = next(f for f in fontes if f["id"] == "instagram")
    assert ig["tipo"] == "instagram" and ig["ig_id"] == "17841456608569190"
    assert json.dumps(ig).count("META_TOKEN") == 0
