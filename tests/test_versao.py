"""A versão da app tem de ser igual no pyproject.toml (Play Store) e no config (ecrã Sobre)."""

import json
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_versao_igual_no_pyproject_e_nos_configs():
    versao = tomllib.loads((RAIZ / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    for caminho in ("src/conf/config.json", "temas/coimbra/config.json"):
        config = json.loads((RAIZ / caminho).read_text("utf-8"))
        assert config["versao"] == versao, caminho


def test_identificador_da_play_store_fixo():
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text("utf-8"))
    assert pyproject["tool"]["flet"]["android"]["bundle_id"] == "net.myowncity.app"
    config = json.loads((RAIZ / "src/conf/config.json").read_text("utf-8"))
    assert config["url_loja"].endswith("id=net.myowncity.app")
