"""Contadores anónimos por evento (backlog A1).

Cada ação soma 1 a um contador no Supabase (função `contar`, ver supabase/10_metricas.sql):
abrir a página do evento, ir à fonte ou à bilheteira, Mapa, Calendário, Partilhar,
guardar nos favoritos e, nos destaques, aparecer no ecrã.

Não se envia nada sobre a pessoa: nem IP guardado, nem identificador do telemóvel,
nem conta. Só "evento X, tipo Y, +1". A chave pública só consegue somar; não consegue
ler nem apagar os números (ficam para o Luis, no Supabase).

Uma falha nunca chega ao resto da app: sem rede, o clique simplesmente não conta.
Para desligar tudo sem nova versão: `"funcionalidades": {"metricas": false}` na
configuração remota.
"""

import json
import sys
from collections.abc import Callable

TIPOS = ("abrir", "fonte", "bilhetes", "mapa", "calendario", "partilhar", "favorito",
         "destaque_visto")
# Estes contam no máximo uma vez por evento enquanto a app está aberta
# (voltar à agenda e redesenhar os destaques não pode inflacionar os números).
UMA_VEZ_POR_SESSAO = frozenset({"abrir", "destaque_visto"})

Enviar = Callable[[str, dict[str, str], bytes], None]


def _enviar_urllib(url: str, cabecalhos: dict[str, str], corpo: bytes) -> None:
    import ssl
    import urllib.request

    try:
        import certifi

        contexto = ssl.create_default_context(cafile=certifi.where())
    except ImportError:  # pragma: no cover
        contexto = ssl.create_default_context()
    pedido = urllib.request.Request(url, data=corpo, headers=cabecalhos, method="POST")
    with urllib.request.urlopen(pedido, timeout=8, context=contexto) as resposta:
        resposta.read()


def _enviar_pyodide(url: str, cabecalhos: dict[str, str], corpo: bytes) -> None:  # pragma: no cover
    from js import XMLHttpRequest  # só existe no browser

    xhr = XMLHttpRequest.new()
    xhr.open("POST", url, True)  # assíncrono: não se espera pela resposta
    for nome, valor in cabecalhos.items():
        xhr.setRequestHeader(nome, valor)
    xhr.send(corpo.decode("utf-8"))


def enviar_padrao() -> Enviar:
    return _enviar_pyodide if sys.platform == "emscripten" else _enviar_urllib


class Metricas:
    def __init__(self, config, enviar: Enviar | None = None):
        self.config = config
        self.enviar = enviar or enviar_padrao()
        self._ja_contados: set[tuple[int, str]] = set()

    def pedido(self, evento_id, tipo: str) -> tuple[str, dict[str, str], bytes] | None:
        """O pedido a fazer, ou None se este clique não deve contar."""
        cfg = self.config
        if tipo not in TIPOS or not isinstance(evento_id, int) or evento_id <= 0:
            return None
        if not cfg.tem_supabase or not cfg.ativo("metricas"):
            return None
        if tipo in UMA_VEZ_POR_SESSAO:
            if (evento_id, tipo) in self._ja_contados:
                return None
            self._ja_contados.add((evento_id, tipo))
        chave = cfg.supabase_anon_key
        cabecalhos = {"apikey": chave, "Authorization": f"Bearer {chave}",
                      "Content-Type": "application/json"}
        corpo = json.dumps({"p_evento": evento_id, "p_tipo": tipo}).encode("utf-8")
        return f"{cfg.supabase_url}/rest/v1/rpc/contar", cabecalhos, corpo

    def enviar_pedido(self, pedido) -> bool:
        """Envia; nunca lança erros. Devolve True se o pedido saiu."""
        if pedido is None:
            return False
        try:
            self.enviar(*pedido)
            return True
        except Exception:
            return False
