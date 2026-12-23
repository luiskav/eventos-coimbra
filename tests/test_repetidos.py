"""Segunda folha (tarefa agendada), categoria Cinema, eventos sem fim e repetidos."""

import json
from datetime import UTC, date, datetime, timedelta

import httpx

from scraper import folha, repetidos, run
from scraper.models import validar_eventos
from scraper.store import Armazem

AGORA = datetime(2026, 11, 22, 9, 0, tzinfo=UTC)
FIXTURE = run.FIXTURES / "tarefa-claude.csv"


def _ler():
    texto = run.datas_relativas(FIXTURE.read_text(encoding="utf-8"), AGORA.date())
    brutos, ignoradas = folha.ler_folha(texto)
    return validar_eventos(brutos, "", AGORA)


def test_folha_da_tarefa_categorias_e_sem_fim():
    validos, rejeitados = _ler()
    por_titulo = {e.titulo: e for e in validos}
    assert por_titulo["Bora Ver: Filme de Teste"].categoria == "cinema"
    assert por_titulo["Conversa de Viajantes"].categoria == "academico"   # Conferência
    assert por_titulo["Oficina de Ilustração"].categoria == "academico"   # Workshop
    nucleo = por_titulo["Núcleo da Guitarra e do Fado de Coimbra"]         # Data fim N/A
    assert nucleo.permanente and nucleo.fim is None and nucleo.preco == "3 €"
    mares = por_titulo["Sob Mares Frágeis"]                                # com Data fim
    assert not mares.permanente and mares.fim.date() == date(2027, 3, 31)
    assert not por_titulo["Concerto de Teste – Café Duplo"].permanente
    assert any("Concerto que já passou" in r for r in rejeitados)


def _ev(titulo, inicio, fim=None, permanente=False):
    return {"titulo": titulo, "inicio": inicio, "fim": fim, "permanente": permanente}


def test_provavel_repetido():
    p = repetidos.provavel_repetido
    assert p(_ev("Al Di Meola – Misty Fest 2026", "2026-11-24T21:00:00+00:00"),
             _ev("Al Di Meola - Misty Fest 2026", "2026-11-24T21:00:00+00:00"))
    assert p(_ev("Tartufo, de Molière | Teatrão", "2026-11-26T21:30:00+00:00"),
             _ev("Teatro Tartufo, de Molière", "2026-11-26T00:00:00+00:00"))   # sem hora
    assert not p(_ev("Mundos Possíveis", "2026-11-25T21:30:00+00:00"),
                 _ev("Mundos Possíveis", "2026-11-26T21:30:00+00:00"))         # outro dia
    assert not p(_ev("Mundos Possíveis", "2026-11-25T15:00:00+00:00"),
                 _ev("Mundos Possíveis", "2026-11-25T21:30:00+00:00"))         # outra sessão
    assert not p(_ev("Concerto de Fado", "2026-11-25T21:30:00+00:00"),
                 _ev("Noite de Jazz", "2026-11-25T21:30:00+00:00"))
    # exposições: períodos que se sobrepõem
    assert p(_ev("Sob Mares Frágeis", "2026-09-30T09:00:00+00:00", "2027-03-31T22:59:00+00:00"),
             _ev("Exposição: Sob Mares Frágeis", "2026-09-25T14:00:00+00:00",
                 permanente=True))
    assert not p(_ev("Juan Muñoz", "2026-10-31T10:00:00+00:00", "2027-02-28T18:00:00+00:00"),
                 _ev("Visita guiada Juan Muñoz", "2026-11-21T10:00:00+00:00"))


def test_complemento_nao_substitui():
    existente = {"inicio": "2026-11-24T21:00:00+00:00", "preco": "10 €", "imagem": None,
                 "descricao": None, "categoria": "outro", "permanente": False}
    novo = {"preco": "12 €", "imagem": "https://x/i.jpg", "descricao": "Concerto.",
            "categoria": "musica", "fim": "2026-11-24T23:00:00+00:00"}
    assert repetidos.complemento(existente, novo) == {
        "imagem": "https://x/i.jpg", "descricao": "Concerto.", "fim": "2026-11-24T23:00:00+00:00",
        "categoria": "musica"}


def test_armazem_completa_repetido_e_grava_novo():
    pedidos = []
    existente = {"id": 9, "chave": "outra|202611242100|grande-auditorio",
                 "titulo": "Al Di Meola - Misty Fest 2026", "inicio": "2026-11-24T21:00:00+00:00",
                 "fim": None, "categoria": "musica", "preco": None, "descricao": "x",
                 "imagem": None, "permanente": False}

    def responder(pedido: httpx.Request):
        pedidos.append(pedido)
        if pedido.method == "GET" and "permanente.is.true" in str(pedido.url):
            return httpx.Response(200, json=[existente])
        if pedido.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(201)

    armazem = Armazem("https://p.supabase.co", "service", httpx.MockTransport(responder))
    eventos, _ = validar_eventos(
        [{"titulo": "Al Di Meola – Misty Fest 2026", "inicio": "2026-11-24T21:00:00",
          "local": "Convento São Francisco", "preco": "35 €", "url": "https://a"},
         {"titulo": "Noite de Jazz", "inicio": "2026-11-24T21:00:00", "local": "Salão Brazil",
          "url": "https://b"}], "", AGORA)
    novos = armazem.gravar_eventos(5, eventos)
    assert novos == 1 and len(armazem.repetidos) == 1 and "#9" in armazem.repetidos[0]
    patch = next(p for p in pedidos if p.method == "PATCH")
    assert patch.url.params["id"] == "eq.9" and json.loads(patch.content) == {"preco": "35 €"}
    post = next(p for p in pedidos if p.method == "POST")
    assert [linha["titulo"] for linha in json.loads(post.content)] == ["Noite de Jazz"]


def test_run_ensaio_fonte_tarefa(capsys, tmp_path):
    fontes = tmp_path / "fontes.yaml"
    fontes.write_text("cidade: Coimbra\nfontes:\n  - id: tarefa-claude\n    nome: Tarefa\n"
                      "    tipo: folha\n    url: https://docs.google.com/x\n    ativa: true\n",
                      encoding="utf-8")
    assert run.main(["--fonte", "tarefa-claude", "--ensaio", "--fontes", str(fontes)]) == 0
    saida = capsys.readouterr().out
    assert "cinema" in saida and "Pêndulo" in saida


def test_app_permanente_e_agrupamento():
    import agenda
    from models import Evento

    inicio = datetime(2026, 9, 30, 9, 0, tzinfo=UTC)
    expo = Evento(id=1, titulo="Núcleo", inicio=inicio, local="Torre", categoria="exposicao",
                  url="https://x", permanente=True)
    assert agenda.formatar_hora(expo) == "10:00 · fim: N/A"
    agora = datetime(2026, 11, 22, 10, 0)
    assert agenda.filtrar([expo], periodo="hoje", agora=agora) == [expo]
    hoje = agora.date()
    concerto = Evento(id=2, titulo="Fado", inicio=datetime(2026, 11, 23, 21, 0, tzinfo=UTC),
                      local="Sala", categoria="musica", url="https://y")
    grupos = agenda.agrupar_por_dia([concerto, expo], hoje)
    assert [d for d, _ in grupos] == [hoje, hoje + timedelta(days=1)]
    assert Evento.de_dict({**expo.para_dict(), "id": 1}).permanente


def test_mesmo_filme_em_cinemas_diferentes_nao_e_repetido():
    p = repetidos.provavel_repetido
    forum = {"titulo": "Michael — Cinemas NOS Fórum Coimbra", "inicio": "2026-11-26T13:45:00+00:00",
             "fim": "2026-12-02T23:59:00+00:00", "local": "Cinemas NOS Fórum Coimbra"}
    alma = {"titulo": "Michael — Cinemas NOS Alma Shopping", "inicio": "2026-11-26T13:20:00+00:00",
            "fim": "2026-12-02T23:59:00+00:00", "local": "Cinemas NOS Alma Shopping"}
    assert not p(forum, alma)
    assert p(forum, {**forum, "titulo": "Michael - Cinemas NOS Forum Coimbra"})
    # exposição: o mesmo museu escrito de outra forma continua a ser repetido
    assert p({"titulo": "Sob Mares Frágeis", "inicio": "2026-09-30T09:00:00+00:00",
              "fim": "2027-03-31T22:59:00+00:00", "local": "UC Exploratório"},
             {"titulo": "Exposição: Sob Mares Frágeis", "inicio": "2026-09-25T14:00:00+00:00",
              "fim": "2027-03-31T17:00:00+00:00",
              "local": "UC Exploratório - Rotunda das Lages, Coimbra"})


def test_songkick_artista_at_sala_e_o_mesmo_concerto():
    from scraper.repetidos import provavel_repetido

    songkick = {"titulo": "Aurea at Convento São Francisco",
                "inicio": "2026-12-22T00:00:00+00:00",
                "local": "Convento São Francisco, Coimbra, Portugal"}
    tarefa = {"titulo": "Aurea | Christmas Movie Songs", "inicio": "2026-12-22T21:30:00+00:00",
              "local": "Convento São Francisco – Grande Auditório, Coimbra"}
    assert provavel_repetido(songkick, tarefa)
    outro_dia = dict(tarefa, inicio="2026-12-23T21:30:00+00:00")
    assert not provavel_repetido(songkick, outro_dia)
    outro_artista = dict(tarefa, titulo="Bárbara Tinoco | Christmas Songs")
    assert not provavel_repetido(songkick, outro_artista)


def test_filmes_diferentes_no_mesmo_cinema_nao_sao_repetidos():
    from scraper.repetidos import provavel_repetido

    base = {"inicio": "2026-11-26T15:00:00+00:00", "fim": "2026-12-02T23:59:00+00:00",
            "local": "Cinemas NOS Alma Shopping, Coimbra"}
    verity = dict(base, titulo="Verity — Cinemas NOS Alma Shopping")
    viana = dict(base, titulo="Viana - A Lenda dos Corações de Ouro — Cinemas NOS Alma Shopping")
    assert not provavel_repetido(verity, viana)
    assert provavel_repetido(verity, dict(base, titulo="Verity – Cinemas NOS Alma Shopping"))


def _sug(titulo, inicio, local="Salão Brazil", fim=None):
    return {"titulo": titulo, "inicio": inicio, "fim": fim, "local": local, "permanente": False}


def test_sugestao_corresponde_ate_dois_dias_na_mesma_sala():
    m = repetidos.mesmo_evento_sugerido
    existente = _sug("Stone Dead", "2026-12-11T00:00:00+00:00",
                     "Salão Brazil, Largo do Poço, 3 – 1.º andar, 3000-335 Coimbra")
    assert m(_sug("Stone Dead | Concerto de Apresentação do Novo Álbum “Milk” + Belaflor",
                  "2026-12-12T22:00:00+00:00"), existente)
    assert not m(_sug("Stone Dead", "2026-12-15T22:00:00+00:00"), existente)   # 4 dias
    assert not m(_sug("Stone Dead", "2026-12-12T22:00:00+00:00", "TAGV"), existente)
    assert not m(_sug("Stone Dead", "2026-12-12T22:00:00+00:00", None), existente)
    assert not m(_sug("Noite de Jazz", "2026-12-12T22:00:00+00:00"), existente)


def test_correcao_da_sugestao_manda():
    existente = {"inicio": "2026-12-11T00:00:00+00:00", "fim": None, "preco": None,
                 "url": "https://agregador/x", "descricao": "Concerto.", "categoria": "musica",
                 "imagem": "https://x/i.jpg"}
    sugestao = {"inicio": "2026-12-12T22:00:00+00:00", "fim": None, "preco": "8 euros",
                "url": "https://salaobrazil.bol.pt/x", "descricao": "Os Stone Dead apresentam.",
                "categoria": "musica", "imagem": None}
    assert repetidos.correcao(existente, sugestao) == {
        "inicio": "2026-12-12T22:00:00+00:00", "preco": "8 euros",
        "url": "https://salaobrazil.bol.pt/x", "descricao": "Os Stone Dead apresentam."}
    # sem link próprio na sugestão (link por omissão do site): fica o que já havia
    sem_link = dict(sugestao, url="https://myowncity.net/", descricao="Curta")
    assert "url" not in repetidos.correcao(existente, sem_link, "https://myowncity.net/")
    assert "descricao" not in repetidos.correcao(existente, sem_link, "https://myowncity.net/")


def _armazem(atuais, pedidos):
    def responder(pedido: httpx.Request):
        pedidos.append(pedido)
        if pedido.method == "GET" and "permanente.is.true" in str(pedido.url):
            return httpx.Response(200, json=atuais)
        if pedido.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(201)
    return Armazem("https://p.supabase.co", "service", httpx.MockTransport(responder))


def test_sugestao_aprovada_corrige_o_evento_e_protege_o():
    agora = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
    existente = {"id": 2308, "chave": "stone-dead|202612110000|salao-brazil",
                 "titulo": "Stone Dead", "inicio": "2026-12-11T00:00:00+00:00", "fim": None,
                 "local": "Salão Brazil, Largo do Poço 3", "categoria": "musica", "preco": None,
                 "descricao": "Concerto.", "imagem": None, "permanente": False,
                 "url": "https://agregador/x", "source_id": 7}
    pedidos = []
    armazem = _armazem([existente], pedidos)
    armazem.fontes_prioritarias = {90}
    eventos, _ = validar_eventos(
        [{"titulo": "Stone Dead | Apresentação de Milk", "inicio": "2026-12-12T22:00:00",
          "local": "Salão Brazil", "preco": "8 euros", "url": "https://salaobrazil.bol.pt/x",
          "descricao": "Os Stone Dead apresentam o novo álbum."}], "", agora)
    assert armazem.gravar_eventos(90, eventos, prioritaria=True) == 0
    assert not [p for p in pedidos if p.method == "POST"]      # não cria outro
    patch = json.loads(next(p for p in pedidos if p.method == "PATCH").content)
    assert patch["source_id"] == 90 and patch["preco"] == "8 euros"
    assert patch["inicio"].startswith("2026-12-12T22:00") and patch["url"].endswith("/x")
    assert "sugestão aprovada" in armazem.repetidos[0]

    # no dia seguinte, a tarefa volta a trazer a linha antiga (mesma chave, data errada):
    # o evento corrigido já não é alterado, só completado
    existente.update(patch)
    pedidos.clear()
    armazem2 = _armazem([existente], pedidos)
    armazem2.fontes_prioritarias = {90}
    antiga, _ = validar_eventos(
        [{"titulo": "Stone Dead", "inicio": "2026-12-11T00:00:00",
          "local": "Salão Brazil, Largo do Poço 3", "url": "https://agregador/x",
          "imagem": "https://x/capa.jpg"}], "", agora)
    antiga_linha = Armazem.para_linha(antiga[0], 7)
    existente["chave"] = antiga_linha["chave"]
    assert armazem2.gravar_eventos(7, antiga) == 0
    assert not [p for p in pedidos if p.method == "POST"]
    patch2 = json.loads(next(p for p in pedidos if p.method == "PATCH").content)
    assert patch2 == {"imagem": "https://x/capa.jpg"}           # só o que faltava


def test_armazem_salta_so_a_linha_recusada():
    """Uma linha recusada pela base de dados (ex.: categoria ainda não aceite) não
    pode fazer perder os outros eventos da mesma fonte."""
    def responder(pedido: httpx.Request):
        if pedido.method == "GET":
            return httpx.Response(200, json=[])
        linhas = json.loads(pedido.content)
        if any(linha["categoria"] == "gastronomia" for linha in linhas):
            return httpx.Response(400, json={"code": "23514"})
        return httpx.Response(201)

    armazem = Armazem("https://p.supabase.co", "service", httpx.MockTransport(responder))
    eventos, _ = validar_eventos(
        [{"titulo": "Mesa de Ano Novo", "inicio": "2026-11-30T10:00:00",
          "local": "Mercado D. Pedro V", "categoria": "gastronomia", "url": "https://a"},
         {"titulo": "Capitão Fausto", "inicio": "2026-11-30T21:30:00",
          "local": "Convento São Francisco", "categoria": "musica", "url": "https://b"}],
        "", AGORA)
    assert armazem.gravar_eventos(5, eventos) == 1
    assert len(armazem.recusados) == 1 and "Mesa de Ano Novo" in armazem.recusados[0]


def test_fontes_vazias_ha_7_dias():
    linhas = ([{"source_id": 397, "encontrados": 0}] * 7          # nunca trouxe nada
              + [{"source_id": 3, "encontrados": 0}] * 6 + [{"source_id": 3, "encontrados": 4}]
              + [{"source_id": 205, "encontrados": 0}] * 2)        # poucas execuções

    def responder(pedido: httpx.Request):
        assert pedido.url.path.endswith("/scrape_runs")
        return httpx.Response(200, json=linhas)

    armazem = Armazem("https://p.supabase.co", "service", httpx.MockTransport(responder))
    assert armazem.fontes_vazias() == [397]
