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
import tarfile
import urllib.request
from pathlib import Path

# pacotes de que o flet precisa no browser (os que existem no Pyodide; os restantes,
# como oauthlib e repath, vêm do PyPI como até aqui)
SEMENTES = ["micropip", "packaging", "msgpack", "httpx", "httpcore", "h11", "anyio",
            "sniffio", "idna", "certifi", "typing-extensions"]
CDN = "https://cdn.jsdelivr.net/pyodide/v{versao}/full/{ficheiro}"
# alternativa quando o jsDelivr falha: o pacote completo da versão, nas releases do GitHub
GITHUB = "https://github.com/pyodide/pyodide/releases/download/{versao}/pyodide-{versao}.tar.bz2"


def _descarregar(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as resposta:
        return resposta.read()


def _do_github(versao: str, ficheiros: set[str], pasta: Path) -> None:
    """Extrai os ficheiros em falta do pacote completo do GitHub (lido em streaming)."""
    print(f"jsDelivr indisponível: a usar {GITHUB.format(versao=versao)}")
    pedido = urllib.request.urlopen(GITHUB.format(versao=versao), timeout=300)
    with tarfile.open(fileobj=pedido, mode="r|bz2") as tar:
        for membro in tar:
            nome = Path(membro.name).name
            if membro.isfile() and nome in ficheiros:
                (pasta / nome).write_bytes(tar.extractfile(membro).read())
                ficheiros.discard(nome)
                if not ficheiros:
                    break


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


def corrigir_url(dist: str) -> None:
    """O flet 1.1.2 escreve flet.pyodideUrl="pyodide/pyodide.mjs" (caminho relativo).
    O import() do Web Worker não aceita esse formato ("Failed to resolve module
    specifier"): passa a ser um URL absoluto, calculado no browser a partir da página."""
    index = Path(dist) / "index.html"
    html = index.read_text(encoding="utf-8")
    errado = 'flet.pyodideUrl="pyodide/pyodide.mjs";'
    certo = 'flet.pyodideUrl=new URL("pyodide/pyodide.mjs", document.baseURI).href;'
    if errado in html:
        index.write_text(html.replace(errado, certo), encoding="utf-8")
        print("ok flet.pyodideUrl absoluto")


def main(dist: str) -> int:
    corrigir_url(dist)
    pasta = Path(dist) / "pyodide"
    lock = json.loads((pasta / "pyodide-lock.json").read_text(encoding="utf-8"))
    versao = json.loads((pasta / "package.json").read_text(encoding="utf-8"))["version"]
    pacotes = lock["packages"]
    nomes = fecho(pacotes, SEMENTES)
    em_falta = set()
    for nome in nomes:
        info = pacotes[nome]
        destino = pasta / info["file_name"]
        if destino.exists():
            continue
        try:
            destino.write_bytes(_descarregar(CDN.format(versao=versao,
                                                        ficheiro=info["file_name"])))
        except OSError:
            em_falta.add(info["file_name"])
    if em_falta:
        _do_github(versao, em_falta, pasta)
        if em_falta:
            print(f"não encontrei: {', '.join(sorted(em_falta))}")
            return 1
    for nome in nomes:
        info = pacotes[nome]
        destino = pasta / info["file_name"]
        if hashlib.sha256(destino.read_bytes()).hexdigest() != info["sha256"]:
            print(f"sha256 errado: {destino.name}")
            return 1
        print(f"ok {destino.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "dist"))
