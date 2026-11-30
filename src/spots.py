"""Os meus spots: locais favoritos, guardados no próprio dispositivo (sem login).

Um spot é o nome do local (a parte antes da primeira vírgula):
"Teatro Académico de Gil Vicente (TAGV), Praça da República, Coimbra"
    -> "Teatro Académico de Gil Vicente (TAGV)".
Um evento pertence a um spot se o local tiver o nome do spot ou a sigla entre
parênteses (assim "auditório TAGV" também conta como TAGV).
"""

import re
from collections import Counter

from agenda import normalizar

CHAVE = "eventos.spots"
MAXIMO_SUGESTOES = 10


def nome_spot(local: str) -> str:
    return (local or "").split(",")[0].strip()


def _sem_parenteses(texto: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", texto).strip()


def chaves(spot: str) -> set[str]:
    """Formas de reconhecer o spot no local de um evento (sem acentos, minúsculas)."""
    base = normalizar(_sem_parenteses(spot))
    resultado = {base} if len(base) >= 4 else set()
    for sigla in re.findall(r"\(([^)]+)\)", spot):
        sigla = normalizar(sigla)
        if len(sigla) >= 3:
            resultado.add(sigla)
    return resultado


def pertence(local: str, spot: str) -> bool:
    texto = normalizar(local)
    for chave in chaves(spot):
        if " " in chave and chave in texto:
            return True
        if re.search(rf"(?<![a-z0-9]){re.escape(chave)}(?![a-z0-9])", texto):
            return True
    return False


def eventos_do_spot(eventos, spot: str) -> list:
    return sorted((e for e in eventos if pertence(e.local, spot)), key=lambda e: e.inicio)


def sugestoes(eventos, guardados: list[str], maximo: int = MAXIMO_SUGESTOES) -> list[tuple]:
    """Os locais com mais eventos que ainda não são spots: [(nome, n.º de eventos)]."""
    contagem: Counter = Counter()
    nomes: dict[str, Counter] = {}
    for ev in eventos:
        nome = nome_spot(ev.local)
        chave = normalizar(_sem_parenteses(nome))
        if len(chave) < 4:
            continue
        contagem[chave] += 1
        nomes.setdefault(chave, Counter())[nome] += 1
    resultado = []
    for chave, n in contagem.most_common():
        nome = nomes[chave].most_common(1)[0][0]
        if n < 2 or any(pertence(nome, g) or pertence(g, nome) for g in guardados):
            continue
        resultado.append((nome, n))
        if len(resultado) >= maximo:
            break
    return resultado


class Spots:
    def __init__(self, armazenamento, chave: str = CHAVE):
        self.armazenamento = armazenamento
        self.chave = chave
        self.nomes: list[str] = []

    async def carregar(self) -> None:
        try:
            guardados = await self.armazenamento.get(self.chave) or []
        except Exception:  # armazenamento indisponível: começa vazio
            guardados = []
        self.nomes = [str(n) for n in guardados if str(n).strip()]

    def _indice(self, nome: str) -> int | None:
        alvo = normalizar(_sem_parenteses(nome))
        for i, guardado in enumerate(self.nomes):
            if normalizar(_sem_parenteses(guardado)) == alvo:
                return i
        return None

    def contem(self, nome: str) -> bool:
        return self._indice(nome) is not None

    async def alternar(self, nome: str) -> bool:
        """Junta ou retira o spot. Devolve True se ficou guardado."""
        nome = nome_spot(nome)
        indice = self._indice(nome)
        if indice is None:
            self.nomes.append(nome)
        else:
            self.nomes.pop(indice)
        await self.armazenamento.set(self.chave, list(self.nomes))
        return indice is None
