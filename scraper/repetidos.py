"""Deteção de eventos repetidos entre fontes diferentes.

A chave única (normalize.chave_evento) só apanha o mesmo evento escrito da mesma
maneira. Duas fontes escrevem muitas vezes o mesmo evento de forma diferente:
  "Al Di Meola – Misty Fest 2026" @ Grande Auditório
  "Al Di Meola - Misty Fest 2026" @ Convento São Francisco
Aqui decide-se se dois eventos são, provavelmente, o mesmo.

Regras (todas têm de se cumprir):
  1. Nomes parecidos: pelo menos 60 % das palavras do nome mais curto aparecem no outro
     (sem contar o "at <sala>" que o Songkick junta ao nome do artista).
  2. Datas compatíveis:
     - eventos de um dia: mesmo dia (hora de Lisboa) e início a menos de 60 minutos,
       ou um deles sem hora (00:00);
     - eventos longos (mais de um dia, ou permanentes): os períodos sobrepõem-se e
       os locais são o mesmo (ex.: o mesmo filme no Fórum e no Alma são dois cartões).
"""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from scraper.normalize import _PALAVRAS_VAZIAS, normalizar

LISBOA = ZoneInfo("Europe/Lisbon")
SEMELHANCA_MINIMA = 0.6
TOLERANCIA = timedelta(minutes=60)
# Palavras que aparecem em muitos títulos e não ajudam a distinguir
_GENERICAS = _PALAVRAS_VAZIAS | {"um", "uma", "com", "para", "por", "sobre", "exposicao",
                                 "concerto", "teatro", "coimbra"}


# Palavras de locais que não distinguem uma sala de outra
_GENERICAS_LOCAL = _GENERICAS | {"cinemas", "cinema", "nos", "sala", "salas", "auditorio",
                                 "centro", "comercial", "shopping", "loja"}


def mesmo_local(a: str | None, b: str | None) -> bool:
    """Sem um dos locais, não se pode dizer que são diferentes."""
    if not a or not b:
        return True
    pa = {p for p in normalizar(a).split() if len(p) > 1 and p not in _GENERICAS_LOCAL}
    pb = {p for p in normalizar(b).split() if len(p) > 1 and p not in _GENERICAS_LOCAL}
    if not pa or not pb:
        return True
    return len(pa & pb) / min(len(pa), len(pb)) >= 0.5


def palavras(titulo: str) -> set[str]:
    return {p for p in normalizar(titulo).split() if len(p) > 1 and p not in _GENERICAS}


def _sem_sala(titulo: str) -> set[str]:
    """Palavras do nome sem a sala que algumas fontes lhe juntam:
    "Aurea at Convento São Francisco" (Songkick) -> {"aurea"};
    "Verity — Cinemas NOS Alma Shopping" (tarefa Cinema) -> {"verity"}."""
    titulo = re.split(r"\s+(?:at|@)\s+", titulo or "", maxsplit=1, flags=re.I)[0]
    partes = re.split(r"\s+[—–-]\s+(?=cinemas?\b)", titulo, maxsplit=1, flags=re.I)
    return palavras(partes[0])


def semelhanca(a: str, b: str) -> float:
    pa, pb = _sem_sala(a), _sem_sala(b)
    if not pa or not pb:
        return 0.0
    return len(pa & pb) / min(len(pa), len(pb))


def _data(valor) -> datetime | None:
    if valor is None or isinstance(valor, datetime):
        return valor
    return datetime.fromisoformat(str(valor).replace("Z", "+00:00"))


def _longo(inicio: datetime, fim: datetime | None, permanente: bool) -> bool:
    return permanente or (fim is not None and fim - inicio > timedelta(days=1))


def provavel_repetido(a: dict, b: dict) -> bool:
    """a e b: dicionários com titulo, inicio, fim (podem faltar) e permanente."""
    if semelhanca(a["titulo"], b["titulo"]) < SEMELHANCA_MINIMA:
        return False
    ia, ib = _data(a["inicio"]), _data(b["inicio"])
    fa, fb = _data(a.get("fim")), _data(b.get("fim"))
    pa, pb = bool(a.get("permanente")), bool(b.get("permanente"))

    if _longo(ia, fa, pa) and _longo(ib, fb, pb):
        if not mesmo_local(a.get("local"), b.get("local")):
            return False
        fim_a = None if pa else (fa or ia)
        fim_b = None if pb else (fb or ib)
        return (fim_b is None or ia <= fim_b) and (fim_a is None or ib <= fim_a)
    if _longo(ia, fa, pa) or _longo(ib, fb, pb):
        return False  # uma exposição e uma sessão com nome parecido não são o mesmo

    la, lb = ia.astimezone(LISBOA), ib.astimezone(LISBOA)
    if la.date() != lb.date():
        return False
    sem_hora = (la.hour, la.minute) == (0, 0) or (lb.hour, lb.minute) == (0, 0)
    return sem_hora or abs(ia - ib) <= TOLERANCIA


# Campos que um repetido pode completar no evento que já existe
CAMPOS_COMPLEMENTO = ("preco", "descricao", "imagem", "fim")


def complemento(existente: dict, novo: dict) -> dict:
    """O que o novo traz e o existente não tem (nunca substitui o que já lá está)."""
    extra = {}
    for campo in CAMPOS_COMPLEMENTO:
        if campo == "fim" and existente.get("permanente"):
            continue
        if not existente.get(campo) and novo.get(campo):
            extra[campo] = novo[campo]
    if existente.get("categoria") == "outro" and novo.get("categoria") not in (None, "outro"):
        extra["categoria"] = novo["categoria"]
    if "fim" in extra and _data(extra["fim"]) < _data(existente["inicio"]):
        del extra["fim"]  # não pode acabar antes de começar
    return extra


# --- Sugestões aprovadas (fontes "prioritárias", ex.: o formulário que o Luis revê) ---
# Uma sugestão aprovada manda: se corresponde a um evento que já existe, corrige-o em vez
# de criar outro. A correspondência é mais larga do que em provavel_repetido(), porque o
# erro mais comum das outras fontes é justamente a data (ex.: Stone Dead a 11 em vez de 12).
DIAS_SUGESTAO = 2
CAMPOS_CORRECAO = ("inicio", "fim", "preco", "url")


def mesmo_evento_sugerido(sugestao: dict, existente: dict) -> bool:
    """Nome parecido, mesma sala e até DIAS_SUGESTAO dias de diferença (só eventos de um dia)."""
    if semelhanca(sugestao["titulo"], existente["titulo"]) < SEMELHANCA_MINIMA:
        return False
    if not (sugestao.get("local") and existente.get("local")):
        return False  # sem sala dos dois lados, não arriscamos corrigir o evento errado
    if not mesmo_local(sugestao["local"], existente["local"]):
        return False
    ia, ie = _data(sugestao["inicio"]), _data(existente["inicio"])
    if _longo(ia, _data(sugestao.get("fim")), bool(sugestao.get("permanente"))) or \
            _longo(ie, _data(existente.get("fim")), bool(existente.get("permanente"))):
        return False
    return abs(ia.astimezone(LISBOA).date() - ie.astimezone(LISBOA).date()) <= \
        timedelta(days=DIAS_SUGESTAO)


def correcao(existente: dict, sugestao: dict, link_padrao: str = "") -> dict:
    """O que a sugestão aprovada muda no evento existente (só o que é diferente).
    Data, hora, fim, preço e link mandam; a descrição só se a da sugestão for mais longa."""
    novo = {}
    for campo in CAMPOS_CORRECAO:
        valor = sugestao.get(campo)
        if campo == "url" and (not valor or valor.rstrip("/") == link_padrao.rstrip("/")):
            continue  # sem link próprio na sugestão: fica o que já havia
        if campo == "preco" and not valor:
            continue
        if campo == "fim":
            if valor != existente.get("fim"):
                novo["fim"] = valor
            continue
        if valor and valor != existente.get(campo):
            novo[campo] = valor
    if "inicio" in novo and _data(novo["inicio"]) == _data(existente.get("inicio")):
        del novo["inicio"]  # o mesmo instante escrito de outra maneira
    if len(sugestao.get("descricao") or "") > len(existente.get("descricao") or ""):
        novo["descricao"] = sugestao["descricao"]
    if existente.get("categoria") == "outro" and sugestao.get("categoria") not in (None, "outro"):
        novo["categoria"] = sugestao["categoria"]
    if not existente.get("imagem") and sugestao.get("imagem"):
        novo["imagem"] = sugestao["imagem"]
    return novo
