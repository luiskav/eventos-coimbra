"""Completa o Pyodide local do site (flet publish --no-cdn) com os pacotes que a app usa.

Com --no-cdn, o site deixa de ir buscar o Pyodide e o CanvasKit ao jsDelivr: tudo é
servido pelo nosso próprio site, e uma falha do jsDelivr (ou da rede até ele) deixa de
impedir a app de arrancar. Mas o flet só copia o núcleo do Pyodide; os pacotes
"pré-compilados" de que o flet precisa (msgpack, httpx e dependências) continuam a ser
pedidos à pasta pyodide/ do site. Este script descarrega-os no momento da publicação
(no GitHub Actions) e confirma o sha256 de cada um.

Uso: python scripts/pyodide_local.py dist
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

# pacotes de que o flet precisa no browser (os que existem no Pyodide; os restantes,
# como oauthlib e repath, vêm do PyPI como até aqui)
SEMENTES = ["micropip", "packaging", "msgpack", "httpx", "httpcore", "h11", "anyio",
            "sniffio", "idna", "certifi", "typing-extensions"]
CDN = "https://cdn.jsdelivr.net/pyodide/v{versao}/full/{ficheiro}"


def fecho(pacotes: dict, sementes: list[str]) -> list[str]:
    """Os pacotes pedidos e todas as dependências deles, pela ordem em que aparecem."""
    vistos: list[str] = []
    pendentes = [s for s in sementes if s in pacotes]
    while pendentes:
        nome = pendentes.pop(0)
        if nome in vistos:
            continue
        vistos.append(nome)
        pendentes += [d for d in pacotes[nome].get("depends", []) if d in pacotes]
    return vistos


def main(dist: str) -> int:
    pasta = Path(dist) / "pyodide"
    lock = json.loads((pasta / "pyodide-lock.json").read_text(encoding="utf-8"))
    versao = json.loads((pasta / "package.json").read_text(encoding="utf-8"))["version"]
    pacotes = lock["packages"]
    for nome in fecho(pacotes, SEMENTES):
        info = pacotes[nome]
        destino = pasta / info["file_name"]
        if not destino.exists():
            url = CDN.format(versao=versao, ficheiro=info["file_name"])
            with urllib.request.urlopen(url, timeout=60) as resposta:
                destino.write_bytes(resposta.read())
        if hashlib.sha256(destino.read_bytes()).hexdigest() != info["sha256"]:
            print(f"sha256 errado: {destino.name}")
            return 1
        print(f"ok {destino.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "dist"))
