"""Subcategorias (versão 1.1): lista partilhada, classificação no scraper e filtros na app."""
from pathlib import Path
from types import SimpleNamespace

from scraper import classificar, subcategorias

RAIZ = Path(__file__).resolve().parent.parent


def test_lista_e_igual_no_scraper_e_na_app():
    assert (RAIZ / "scraper/subcategorias.py").read_bytes() == \
        (RAIZ / "src/subcategorias.py").read_bytes()


def test_codigos_estaveis_e_topicos():
    musica = subcategorias.SUBCATEGORIAS["musica"]
    assert list(musica)[:3] == ["rock", "indie", "jazz-blues"]
    assert "outros" in subcategorias.SUBCATEGORIAS["teatro"]
    assert subcategorias.codigo("Hóquei em patins") == "hoquei-em-patins"
    assert subcategorias.topico("musica", "jazz-blues") == "sub_musica_jazz_blues"
    assert subcategorias.nome("teatro", "stand-up", "en") == "Stand-up/Comedy"
    from scraper.modalidades import MODALIDADES
    assert set(MODALIDADES) == set(subcategorias.MODALIDADES_EN)


def test_desporto_pela_modalidade_do_titulo():
    assert classificar.do_desporto({"titulo": "Basquetebol: AAC x Galomar"}) == "basquetebol"
    assert classificar.do_desporto({"titulo": "Hóquei em patins: AAC x Porto"}) == \
        "hoquei-em-patins"
    assert classificar.do_desporto({"titulo": "Grande jogo", "descricao": None}) == "outros"


def test_precisa_de_classificacao():
    assert classificar.precisa({"categoria": "musica", "subcategoria": None})
    assert classificar.precisa({"categoria": "musica", "subcategoria": "stand-up"})
    assert not classificar.precisa({"categoria": "musica", "subcategoria": "fado"})
    assert not classificar.precisa({"categoria": "gastronomia", "subcategoria": None})


class ClaudeFalso:
    def __init__(self, respostas):
        self.respostas = respostas
        self.pedidos = []
        self.messages = self

    def create(self, **kwargs):
        self.pedidos.append(kwargs)
        bloco = SimpleNamespace(type="tool_use", input={"eventos": self.respostas})
        return SimpleNamespace(content=[bloco], usage=SimpleNamespace(input_tokens=100,
                                                                      output_tokens=20))


class ArmazemFalso:
    def __init__(self, eventos):
        self.eventos = eventos
        self.mudancas = {}

    def eventos_atuais(self):
        return self.eventos

    def atualizar_evento(self, id_, mudancas):
        self.mudancas[id_] = mudancas


def test_classificar_valida_respostas_e_muda_stand_up_de_categoria():
    eventos = [
        {"id": 1, "categoria": "musica", "subcategoria": None, "titulo": "Stone Dead",
         "local": "Salão Brazil", "descricao": "rock alternativo"},
        {"id": 2, "categoria": "outro", "subcategoria": None,
         "titulo": "Stand Up Comedy - Phil Nichol", "local": "Caldeiras", "descricao": ""},
        {"id": 3, "categoria": "musica", "subcategoria": None, "titulo": "?", "local": "",
         "descricao": ""},
        {"id": 4, "categoria": "desporto", "subcategoria": None,
         "titulo": "Andebol: AAC x Benfica", "local": "Pavilhão", "descricao": ""},
        {"id": 5, "categoria": "musica", "subcategoria": "fado", "titulo": "Fado ao centro",
         "local": "", "descricao": ""},
    ]
    claude = ClaudeFalso([
        {"id": 1, "categoria": "musica", "subcategoria": "rock"},
        {"id": 2, "categoria": "teatro", "subcategoria": "stand-up"},
        {"id": 3, "categoria": "musica", "subcategoria": "inventada"},
        {"id": 99, "categoria": "musica", "subcategoria": "pop"},
    ])
    armazem = ArmazemFalso(eventos)
    resumo = classificar.classificar(armazem, claude)
    assert armazem.mudancas == {
        1: {"subcategoria": "rock"},
        2: {"subcategoria": "stand-up", "categoria": "teatro"},
        3: {"subcategoria": "outros"},
        4: {"subcategoria": "andebol"},
    }
    assert resumo.classificados == 4 and resumo.mudaram_categoria == 1
    assert len(claude.pedidos) == 1  # o desporto e o já classificado não vão ao Claude
    assert "Stand Up Comedy - Phil Nichol" in claude.pedidos[0]["messages"][0]["content"]


def test_filtro_de_subcategorias_na_agenda(config):
    from datetime import UTC, datetime

    from tests.conftest import fazer_evento
    from tests.test_views import criar_app, textos

    def ev(i, sub, cat="musica"):
        e = fazer_evento(i, f"Concerto {i}", datetime(2026, 12, 20, 21, 0, tzinfo=UTC),
                         categoria=cat)
        return e.__class__(**{**e.__dict__, "subcategoria": sub})

    eventos = [ev(1, "rock"), ev(2, "fado"), ev(3, None), ev(4, "rock"),
               ev(5, "stand-up", "teatro")]
    app, pagina = criar_app(config, eventos)
    agenda = app.ecra_agenda
    agenda.periodo = "tudo"
    agenda._escolher_categoria("musica")
    assert [c for c, _, _ in agenda.subcategorias_disponiveis()] == ["rock", "fado", "outros"]
    assert agenda.linha_subcategorias.visible
    agenda._escolher_subcategoria("rock")
    assert {e.id for e in agenda.eventos_visiveis()} == {1, 4}
    agenda._escolher_subcategoria("outros")  # sem subcategoria conta como "Outros"
    assert {e.id for e in agenda.eventos_visiveis()} == {1, 3, 4}
    agenda._escolher_categoria("teatro")  # duas categorias: sem subcategorias
    assert agenda.subcategorias == frozenset() and not agenda.linha_subcategorias.visible
    app.abrir_evento(eventos[0])
    assert "Música · Rock" in textos(pagina.views[-1])


def test_stand_up_em_musica_tambem_vai_para_teatro():
    eventos = [{"id": 8, "categoria": "musica", "subcategoria": None,
                "titulo": "Stand Up Comedy - Glenn Wool", "local": "", "descricao": ""},
               {"id": 9, "categoria": "musica", "subcategoria": None,
                "titulo": "Concerto", "local": "", "descricao": ""}]
    claude = ClaudeFalso([{"id": 8, "categoria": "teatro", "subcategoria": "stand-up"},
                          {"id": 9, "categoria": "exposicao", "subcategoria": "arte"}])
    armazem = ArmazemFalso(eventos)
    classificar.classificar(armazem, claude)
    assert armazem.mudancas == {8: {"subcategoria": "stand-up", "categoria": "teatro"},
                                9: {"subcategoria": "outros"}}


def test_regras_fixas_do_luis():
    assert classificar.pela_regra({"categoria": "musica", "titulo": "QuebraJazz: Orquestra X",
                                   "local": "Quinta das Lágrimas"}) == "jazz-blues"
    assert classificar.pela_regra({"categoria": "musica", "titulo": "Matinée – Veludo",
                                   "local": "Casa das Artes Bissaya Barreto"}) == "eletronica"
    assert classificar.pela_regra({"categoria": "musica", "titulo": "Matinée – Veludo",
                                   "local": "Salão Brazil"}) is None
