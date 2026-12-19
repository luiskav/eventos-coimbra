from datetime import UTC, datetime

from scraper.models import validar_eventos

AGORA = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


def _bruto(local, descricao=None):
    return {"titulo": "Exposição", "inicio": "2026-12-20T18:00:00", "local": local,
            "categoria": "exposicao", "url": "https://capcoimbra.org/x", "descricao": descricao}


def test_rejeita_local_noutro_pais():
    validos, rejeitados = validar_eventos(
        [_bruto("Marshallhúsið, Reykjavík, Iceland")], "https://capcoimbra.org", AGORA)
    assert validos == [] and "fora do concelho" in rejeitados[0]


def test_rejeita_quando_a_descricao_diz_que_e_fora():
    validos, _ = validar_eventos(
        [_bruto("Kling & Bang", "Exposição coletiva. Não se realiza no concelho de Coimbra.")],
        "https://capcoimbra.org", AGORA)
    assert validos == []


def test_aceita_eventos_do_concelho():
    validos, _ = validar_eventos(
        [_bruto("Sociedade Recreativa de Ceira, Ceira", "Concerto em Coimbra."),
         _bruto("Instituto de Estudos Brasileiros (piso 5, FLUC)")],
        "https://capcoimbra.org", AGORA)
    assert len(validos) == 2
