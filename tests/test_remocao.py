"""Termos e ecrã Sobre explicam a recolha automática e como pedir remoção."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_termos_explicam_robo_e_remocao():
    pt = (RAIZ / "docs/termos.md").read_text(encoding="utf-8")
    en = (RAIZ / "docs/terms.md").read_text(encoding="utf-8")
    for texto in (pt, en):
        assert "MyOwnCityBot" in texto and "robots.txt" in texto and "{contacto}" in texto
    assert "3 dias úteis" in pt and "3 working days" in en


def test_contacto_publico_e_o_do_dominio():
    for f in ("src/conf/config.json", "temas/coimbra/config.json"):
        cfg = json.loads((RAIZ / f).read_text(encoding="utf-8"))
        assert cfg["contacto"] == "info@myowncity.net"


def test_sobre_menciona_remocao():
    import sys
    sys.path.insert(0, str(RAIZ / "src"))
    import i18n
    assert "retirar" in i18n.TEXTOS["pt"]["aviso_fonte"]
    assert "removed" in i18n.TEXTOS["en"]["aviso_fonte"]
