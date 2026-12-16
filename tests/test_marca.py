"""Marca comercial (Cidral Solutions) ao lado do nome legal."""
import json
from pathlib import Path

from scripts import paginas_legais as pl

RAIZ = Path(__file__).resolve().parents[1]


def _cfg(**extra):
    base = {"nome": "My Own City", "cidade": "Coimbra", "contacto": "info@x.pt",
            "responsavel": "Empresa Lda", "data_textos_legais": "2026-11-29"}
    base.update(extra)
    return base


def test_sem_marca_fica_so_o_nome_legal():
    assert pl._responsavel(_cfg()) == "Empresa Lda"


def test_marca_em_portugues_e_ingles():
    cfg = _cfg(marca="Cidral Solutions")
    assert pl._responsavel(cfg, "pt") == "Cidral Solutions, marca de Empresa Lda"
    assert pl._responsavel(cfg, "en") == "Cidral Solutions, a brand of Empresa Lda"


def test_paginas_legais_mostram_marca_e_empresa():
    cfg = _cfg(marca="Cidral Solutions")
    assert "Cidral Solutions, marca de Empresa Lda" in pl.pagina("privacidade", cfg)
    assert "Cidral Solutions, a brand of Empresa Lda" in pl.pagina("terms", cfg)


def test_configs_iguais_e_com_marca():
    a = json.loads((RAIZ / "src/conf/config.json").read_text(encoding="utf-8"))
    b = json.loads((RAIZ / "temas/coimbra/config.json").read_text(encoding="utf-8"))
    assert a == b
    assert a["marca"] == "Cidral Solutions"
    assert a["responsavel"] == "Sampaio & Cavaleiro, Unipessoal, Lda"
