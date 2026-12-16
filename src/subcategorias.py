"""Subcategorias dos eventos (versão 1.1, decididas pelo Luis a 16 dez 2026).

ESTE FICHEIRO EXISTE EM DOIS SÍTIOS, IGUAIS: scraper/subcategorias.py (quem classifica)
e src/subcategorias.py (a app, que mostra os filtros). O teste
tests/test_subcategorias.py confirma que são iguais: muda os dois ao mesmo tempo.

Os códigos (ex.: "rock", "stand-up") nunca mudam depois de publicados: ficam gravados
na base de dados e, no futuro, servem de "tópico" para as notificações das
subcategorias favoritas (ex.: tópico "sub_musica_rock"). Os nomes mostrados podem mudar.
No desporto, as subcategorias são as modalidades (ver scraper/modalidades.py).
"""

import unicodedata

OUTROS = "outros"

# categoria -> código -> (nome em português, nome em inglês); a ordem é a dos filtros
SUBCATEGORIAS: dict[str, dict[str, tuple[str, str]]] = {
    "musica": {
        "rock": ("Rock", "Rock"),
        "indie": ("Indie", "Indie"),
        "jazz-blues": ("Jazz/Blues", "Jazz/Blues"),
        "classica-coral": ("Clássica/Coral", "Classical/Choral"),
        "fado": ("Fado", "Fado"),
        "pop": ("Pop", "Pop"),
        "eletronica": ("Eletrónica/DJ", "Electronic/DJ"),
        "hip-hop": ("Hip-hop", "Hip-hop"),
        "mundo": ("Músicas do mundo/Tradicional", "World/Traditional"),
        "metal-punk": ("Metal/Punk", "Metal/Punk"),
        OUTROS: ("Outros", "Other"),
    },
    "cinema": {
        "em-cartaz": ("Em cartaz", "Now showing"),
        "ciclos": ("Ciclos e cineclube", "Film clubs & series"),
        "documentario": ("Documentário", "Documentary"),
        "infantil": ("Infantil", "For kids"),
        OUTROS: ("Outros", "Other"),
    },
    "academico": {
        "conferencias": ("Conferências e seminários", "Talks & seminars"),
        "oficinas": ("Oficinas e aulas abertas", "Workshops & open classes"),
        "livros": ("Livros e leitura", "Books & reading"),
        "erasmus": ("Erasmus e estudantes", "Erasmus & students"),
        OUTROS: ("Outros", "Other"),
    },
    "teatro": {
        "teatro": ("Teatro", "Theatre"),
        "stand-up": ("Stand-up/Comédia", "Stand-up/Comedy"),
        "danca": ("Dança", "Dance"),
        "musical": ("Musical", "Musical"),
        "leituras": ("Leituras e poesia", "Readings & poetry"),
        OUTROS: ("Outros", "Other"),
    },
    "exposicao": {
        "arte": ("Arte", "Art"),
        "historia": ("História e património", "History & heritage"),
        "ciencia": ("Ciência", "Science"),
        "visitas": ("Visitas guiadas", "Guided tours"),
        OUTROS: ("Outras", "Other"),
    },
    "feira": {
        "artesanato": ("Mercados e artesanato", "Markets & crafts"),
        "natal": ("Mercados de Natal", "Christmas markets"),
        "velharias": ("Velharias", "Flea markets"),
        "comida-vinho": ("Comida e vinho", "Food & wine"),
        OUTROS: ("Outras", "Other"),
    },
    "familia": {
        "conto": ("Hora do conto", "Story time"),
        "espetaculos": ("Espetáculos e musicais", "Shows & musicals"),
        "oficinas": ("Oficinas", "Workshops"),
        "bebes": ("Bebés", "Babies"),
        OUTROS: ("Outros", "Other"),
    },
    "outro": {
        "jogos": ("Jogos e quizzes", "Games & quizzes"),
        "conversas": ("Conversas e debates", "Talks & debates"),
        "oficinas": ("Oficinas", "Workshops"),
        OUTROS: ("Outros", "Other"),
    },
}

# Desporto: as modalidades (os mesmos nomes de scraper/modalidades.py) e o nome em inglês
MODALIDADES_EN: dict[str, str] = {
    "Futsal": "Futsal", "Futebol de praia": "Beach soccer", "Futebol": "Football",
    "Basquetebol": "Basketball", "Andebol": "Handball", "Voleibol de praia": "Beach volleyball",
    "Voleibol": "Volleyball", "Hóquei em patins": "Roller hockey", "Rugby": "Rugby",
    "Polo aquático": "Water polo", "Natação": "Swimming", "Atletismo": "Athletics",
    "Ciclismo": "Cycling", "Triatlo": "Triathlon", "Ténis de mesa": "Table tennis",
    "Ténis": "Tennis", "Padel": "Padel", "Badminton": "Badminton", "Ginástica": "Gymnastics",
    "Patinagem": "Skating", "Judo": "Judo", "Jiu-Jitsu": "Jiu-Jitsu", "Karaté": "Karate",
    "Taekwondo": "Taekwondo", "Boxe": "Boxing", "Esgrima": "Fencing", "Xadrez": "Chess",
    "Remo": "Rowing", "Canoagem": "Canoeing", "Escalada": "Climbing", "Golfe": "Golf",
    "Hipismo": "Equestrian", "Tiro com arco": "Archery",
}


def codigo(nome: str) -> str:
    """'Hóquei em patins' -> 'hoquei-em-patins' (sem acentos, minúsculas, hífens)."""
    sem_acentos = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return "-".join("".join(c if c.isalnum() else " " for c in sem_acentos.lower()).split())


SUBCATEGORIAS["desporto"] = {codigo(pt): (pt, en) for pt, en in MODALIDADES_EN.items()}
SUBCATEGORIAS["desporto"][OUTROS] = ("Outras", "Other")


def valida(categoria: str, subcategoria: str | None) -> bool:
    return bool(subcategoria) and subcategoria in SUBCATEGORIAS.get(categoria, {})


def nome(categoria: str, subcategoria: str, idioma: str = "pt") -> str:
    pt, en = SUBCATEGORIAS.get(categoria, {}).get(subcategoria, (subcategoria, subcategoria))
    return en if idioma == "en" else pt


def topico(categoria: str, subcategoria: str) -> str:
    """Nome do tópico de notificações (futuro): 'sub_musica_rock'."""
    return f"sub_{categoria}_{subcategoria}".replace("-", "_")
