"""Subcategoria de cada evento (versão 1.1): corre no fim de cada recolha.

Funciona para todas as fontes (páginas, Instagram, folhas das tarefas, sugestões),
porque classifica o que já está na base de dados: os eventos atuais sem subcategoria
(ou com uma que já não serve à categoria).

- Desporto: a modalidade do título ("Basquetebol: AAC x ...") -> "basquetebol". Sem Claude.
- Restantes: o Claude Haiku lê o título, o local e a descrição, em lotes de 40, e escolhe
  uma das subcategorias da categoria (scraper/subcategorias.py). Sem certeza: "outros".
- Stand-up vai sempre para teatro / stand-up (vinha às vezes em "outro" ou "musica"), e
  eventos de "outro" que são claramente de outra categoria mudam para essa.

Uso à parte (para classificar tudo de uma vez): python -m scraper.run --fonte subcategorias
"""

from dataclasses import dataclass, field

from scraper import modalidades, subcategorias
from scraper.extract import MODELO, novo_cliente
from scraper.normalize import normalizar

# Regras fixas, decididas pelo Luis (16 dez 2026): valem antes do Claude.
# (categoria, palavra no título, palavra no local, subcategoria); palavras sem acentos
REGRAS: list[tuple[str, str, str, str]] = [
    ("musica", "quebrajazz", "", "jazz-blues"),          # festival QuebraJazz: tudo jazz
    ("musica", "matinee", "bissaya", "eletronica"),       # Matinées da Casa das Artes
    ("musica", "matine", "casa das artes", "eletronica"),
]

LOTE = 40
MAX_POR_EXECUCAO = 600  # chega para a base toda; o resto fica para a próxima

FERRAMENTA = {
    "name": "guardar_subcategorias",
    "description": "Guarda a subcategoria de cada evento.",
    "input_schema": {
        "type": "object",
        "properties": {
            "eventos": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer"},
                        "categoria": {"type": "string",
                                      "description": "A categoria do evento (a mesma que "
                                                     "recebeste, salvo a regra do stand-up)"},
                        "subcategoria": {"type": "string",
                                         "description": "Um dos códigos da lista dessa "
                                                        "categoria"},
                    },
                    "required": ["id", "categoria", "subcategoria"],
                },
            }
        },
        "required": ["eventos"],
    },
}

INSTRUCOES = """Classifica cada evento de uma agenda cultural de Coimbra numa subcategoria.
Usa só os códigos da lista da categoria do evento. Se não houver pistas claras no título,
no local ou na descrição, usa "outros". Na música, decide pelo género dos artistas ou do
concerto (ex.: tunas e música coral: "classica-coral"; cante, música tradicional e de
outros países: "mundo"; DJ sets: "eletronica"). No cinema, "em-cartaz" são os filmes das
salas comerciais (ex.: Cinemas NOS) e "ciclos" as sessões de cineclubes, ciclos e salas
culturais. Exceções: stand-up e comédia são sempre categoria "teatro", subcategoria
"stand-up", seja qual for a categoria que recebeste; e um evento da categoria "outro" que
seja claramente de outra categoria da lista muda para essa categoria.

Subcategorias por categoria:
{lista}

Eventos (id | categoria | título | local | descrição):
{eventos}"""


@dataclass
class Resumo:
    classificados: int = 0
    mudaram_categoria: int = 0
    tokens_entrada: int = 0
    tokens_saida: int = 0
    erros: list[str] = field(default_factory=list)


def precisa(evento: dict) -> bool:
    """Sem subcategoria, ou com uma que não pertence à categoria atual."""
    categoria = evento.get("categoria") or "outro"
    if categoria not in subcategorias.SUBCATEGORIAS:
        return False
    return not subcategorias.valida(categoria, evento.get("subcategoria"))


def pela_regra(evento: dict) -> str | None:
    titulo = normalizar(evento.get("titulo") or "")
    local = normalizar(evento.get("local") or "")
    for categoria, no_titulo, no_local, sub in REGRAS:
        if evento.get("categoria") == categoria and no_titulo in titulo and no_local in local:
            return sub
    return None


def do_desporto(evento: dict) -> str:
    modalidade = modalidades.detetar(evento.get("titulo")) or \
        modalidades.detetar(evento.get("descricao"))
    sub = subcategorias.codigo(modalidade) if modalidade else subcategorias.OUTROS
    return sub if subcategorias.valida("desporto", sub) else subcategorias.OUTROS


def _lista() -> str:
    return "\n".join(f"- {cat}: {', '.join(subs)}"
                     for cat, subs in subcategorias.SUBCATEGORIAS.items() if cat != "desporto")


def _linha(ev: dict) -> str:
    descricao = (ev.get("descricao") or "").replace("\n", " ")[:220]
    local = ev.get("local") or ""
    return f"{ev['id']} | {ev['categoria']} | {ev['titulo']} | {local} | {descricao}"


def pedir_ao_claude(eventos: list[dict], cliente=None) -> tuple[dict[int, tuple[str, str]],
                                                                  int, int]:
    """{id: (categoria, subcategoria)} já validados; e os tokens gastos."""
    cliente = cliente or novo_cliente()
    resposta = cliente.messages.create(
        model=MODELO, max_tokens=4000, tools=[FERRAMENTA],
        tool_choice={"type": "tool", "name": "guardar_subcategorias"},
        messages=[{"role": "user", "content": INSTRUCOES.format(
            lista=_lista(), eventos="\n".join(_linha(ev) for ev in eventos))}],
    )
    bloco = next((b for b in resposta.content if b.type == "tool_use"), None)
    originais = {ev["id"]: ev for ev in eventos}
    resultado: dict[int, tuple[str, str]] = {}
    for item in (bloco.input.get("eventos", []) if bloco else []):
        original = originais.get(item.get("id"))
        if original is None:
            continue
        categoria = original["categoria"]
        nova, sub = item.get("categoria") or categoria, item.get("subcategoria")
        muda = categoria == "outro" or (nova, sub) == ("teatro", "stand-up")
        if nova != categoria and muda and nova != "desporto" and subcategorias.valida(nova, sub):
            categoria = nova  # ex.: stand-up que estava em "outro" ou em "musica"
        if not subcategorias.valida(categoria, sub):
            sub = subcategorias.OUTROS
        resultado[original["id"]] = (categoria, sub)
    uso = getattr(resposta, "usage", None)
    return (resultado, getattr(uso, "input_tokens", 0) or 0,
            getattr(uso, "output_tokens", 0) or 0)


def classificar(armazem, cliente=None, maximo: int = MAX_POR_EXECUCAO) -> Resumo:
    resumo = Resumo()
    pendentes = [ev for ev in armazem.eventos_atuais() if precisa(ev)][:maximo]
    novos: dict[int, tuple[str, str]] = {}
    for ev in pendentes:
        if ev["categoria"] == "desporto":
            novos[ev["id"]] = ("desporto", do_desporto(ev))
        elif (sub := pela_regra(ev)) is not None:
            novos[ev["id"]] = (ev["categoria"], sub)
    outros = [ev for ev in pendentes if ev["id"] not in novos]
    for i in range(0, len(outros), LOTE):
        lote = outros[i:i + LOTE]
        try:
            resultado, entrada, saida = pedir_ao_claude(lote, cliente)
        except Exception as erro:  # um lote com erro não pára a recolha
            resumo.erros.append(f"lote {i // LOTE + 1}: {type(erro).__name__}: {erro}"[:200])
            continue
        novos.update(resultado)
        resumo.tokens_entrada += entrada
        resumo.tokens_saida += saida
    categorias = {ev["id"]: ev["categoria"] for ev in pendentes}
    for id_, (categoria, sub) in novos.items():
        mudancas = {"subcategoria": sub}
        if categoria != categorias[id_]:
            mudancas["categoria"] = categoria
            resumo.mudaram_categoria += 1
        armazem.atualizar_evento(id_, mudancas)
        resumo.classificados += 1
    return resumo
