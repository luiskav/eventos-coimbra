"""Configuração remota: o que pode mudar sem publicar uma nova versão da app.

O deploy do site gera `config-remoto.json` (só com os CAMPOS abaixo, tirados do
src/conf/config.json). A app lê-o ao arrancar, guarda uma cópia no dispositivo e
sobrepõe esses valores aos que vieram dentro da app. Cada campo é validado à parte:
um valor errado é ignorado e fica o de dentro da app, por isso um engano no
ficheiro nunca deixa a app sem configuração.

Nunca vêm de fora: nome, cores do tema, letras, versão, Supabase.
"""

import json
import re
from dataclasses import replace
from datetime import date

from config import Config

NOME_FICHEIRO = "config-remoto.json"
CHAVE_CACHE = "eventos.config_remoto"
PERIODOS_VALIDOS = ("hoje", "amanha", "fim_de_semana", "tudo")
FUNCIONALIDADES = ("gratis", "sugerir", "partilha", "destaques", "metricas", "app_android",
                   "faixa_app")

_TEXTO = "texto"
_LINK = "link"  # https://... (ou mailto: no contacto)
_LISTA = "lista de textos"
_DICT = "dicionário de textos"
_CORES = "dicionário de cores"

CAMPOS: dict[str, str] = {
    # 1. Textos e conteúdos
    "slogan": _TEXTO, "slogan_en": _TEXTO,
    "texto_sobre": _TEXTO, "texto_sobre_en": _TEXTO,
    "frases_sobre": _LISTA, "frases_sobre_en": _LISTA,
    "marca": _TEXTO, "contacto": _TEXTO,
    "url_sugerir": _LINK, "url_site": _LINK, "url_loja": _LINK,
    # 2. Categorias (a ordem do ficheiro é a ordem dos botões)
    "categorias": _DICT, "categorias_en": _DICT, "cores_categorias": _CORES,
    # 3. Comportamento da agenda
    "periodo_inicial": "período", "por_pagina": "número", "dias_agenda": "número",
    # 4. Aviso, versão mínima e interruptores
    "aviso": "aviso", "versao_minima": _TEXTO, "funcionalidades": "interruptores",
}

_COR = re.compile(r"^#[0-9A-Fa-f]{6}$")
_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _e_link(valor) -> bool:
    return isinstance(valor, str) and (valor == "" or valor.startswith("https://"))


def _validar(campo: str, valor):
    """Devolve o valor se for válido; senão, levanta ValueError."""
    tipo = CAMPOS[campo]
    ok = False
    if tipo == _TEXTO:
        ok = isinstance(valor, str)
    elif tipo == _LINK:
        ok = _e_link(valor)
    elif tipo == _LISTA:
        ok = isinstance(valor, list) and all(isinstance(v, str) and v for v in valor)
    elif tipo == _DICT:
        ok = isinstance(valor, dict) and all(
            isinstance(k, str) and k and isinstance(v, str) and v for k, v in valor.items())
        ok = ok and (campo != "categorias" or bool(valor))
    elif tipo == _CORES:
        ok = isinstance(valor, dict) and all(
            isinstance(v, str) and _COR.match(v) for v in valor.values())
    elif tipo == "período":
        ok = valor in PERIODOS_VALIDOS
    elif tipo == "número":
        limites = (1, 365) if campo == "dias_agenda" else (10, 200)
        ok = isinstance(valor, int) and not isinstance(valor, bool) and (
            limites[0] <= valor <= limites[1])
    elif tipo == "aviso":
        ok = isinstance(valor, dict) and (not valor or (
            isinstance(valor.get("texto"), str) and valor["texto"]
            and isinstance(valor.get("texto_en", ""), str)
            and _e_link(valor.get("link", ""))
            and all(_DATA.match(valor[k]) for k in ("desde", "ate") if k in valor)))
    elif tipo == "interruptores":
        ok = isinstance(valor, dict) and all(
            k in FUNCIONALIDADES and isinstance(v, bool) for k, v in valor.items())
    if not ok:
        raise ValueError(f"{campo}: esperava {tipo}")
    return valor


def aplicar(base: Config, dados) -> tuple[Config, list[str]]:
    """Sobrepõe os campos válidos de `dados` à configuração `base`.
    Devolve a nova configuração e a lista de campos ignorados (para os logs)."""
    if not isinstance(dados, dict):
        return base, ["(o ficheiro não é um objeto JSON)"]
    novos, ignorados = {}, []
    for campo, valor in dados.items():
        if campo not in CAMPOS or campo not in Config.__dataclass_fields__:
            continue  # campos desconhecidos (ou proibidos, como cores do tema): ignora
        try:
            novos[campo] = _validar(campo, valor)
        except ValueError as erro:
            ignorados.append(str(erro))
    return (replace(base, **novos) if novos else base), ignorados


def ficheiro_remoto(config_json: dict) -> str:
    """O conteúdo de config-remoto.json, a partir do config.json do repositório."""
    return json.dumps({c: config_json[c] for c in CAMPOS if c in config_json},
                      ensure_ascii=False, indent=2) + "\n"


def url(config: Config) -> str:
    return f"{config.url_site.rstrip('/')}/{NOME_FICHEIRO}" if config.url_site else ""


# ---------------------------------------------------------------------------
# Aviso no topo da agenda e aviso de nova versão
# ---------------------------------------------------------------------------
def aviso_ativo(config: Config, hoje: date, lingua: str = "pt") -> tuple[str, str] | None:
    """(texto, link) do aviso, se existir e estiver dentro das datas."""
    aviso = config.aviso or {}
    if not aviso.get("texto"):
        return None
    if aviso.get("desde") and hoje < date.fromisoformat(aviso["desde"]):
        return None
    if aviso.get("ate") and hoje > date.fromisoformat(aviso["ate"]):
        return None
    texto = aviso.get("texto_en") if lingua == "en" and aviso.get("texto_en") else aviso["texto"]
    return texto, aviso.get("link", "")


def _numeros(versao: str) -> tuple[int, ...]:
    """'0.9.0 beta' -> (0, 9, 0)."""
    return tuple(int(n) for n in re.findall(r"\d+", versao or "")[:3])


def precisa_atualizar(versao: str, minima: str) -> bool:
    """True se a versão instalada for mais antiga do que a mínima recomendada."""
    atual, alvo = _numeros(versao), _numeros(minima)
    return bool(atual and alvo) and atual < alvo
