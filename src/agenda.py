"""Lógica da agenda, sem interface (Fase 3, tarefas 3.3 e 3.4; Fase 4, tarefa 4.3).

Tudo aqui são funções puras: recebem dados, devolvem dados.
Por isso são fáceis de testar com pytest (tests/test_agenda.py).
"""

import re
import unicodedata
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from urllib.parse import quote, urlencode, urlparse

import i18n
from i18n import t
from models import Evento

# ---------------------------------------------------------------------------
# Hora de Portugal continental, sem depender de zoneinfo (que pode não
# existir no browser). Regra da UE: hora de verão (+1 h) entre o último
# domingo de março e o último domingo de outubro, às 01:00 UTC.
# ---------------------------------------------------------------------------


def _ultimo_domingo(ano: int, mes: int) -> date:
    ultimo_dia = date(ano, mes + 1, 1) - timedelta(days=1)
    return ultimo_dia - timedelta(days=(ultimo_dia.weekday() - 6) % 7)


def desvio_lisboa(dt_utc: datetime) -> timedelta:
    """0 h no inverno, +1 h no verão."""
    ano = dt_utc.year
    inicio_verao = datetime.combine(_ultimo_domingo(ano, 3), datetime.min.time(), UTC)
    fim_verao = datetime.combine(_ultimo_domingo(ano, 10), datetime.min.time(), UTC)
    inicio_verao += timedelta(hours=1)
    fim_verao += timedelta(hours=1)
    return timedelta(hours=1) if inicio_verao <= dt_utc < fim_verao else timedelta(0)


def hora_local(dt_utc: datetime) -> datetime:
    """Converte UTC para a hora de Lisboa (devolve datetime sem fuso)."""
    dt_utc = dt_utc.astimezone(UTC)
    return (dt_utc + desvio_lisboa(dt_utc)).replace(tzinfo=None)


def agora_local() -> datetime:
    return hora_local(datetime.now(UTC))


# ---------------------------------------------------------------------------
# Períodos e filtros
# ---------------------------------------------------------------------------

PERIODOS = {
    "hoje": "Hoje",
    "amanha": "Amanhã",
    "fim_de_semana": "Fim de semana",
    "tudo": "Tudo",  # todos os eventos futuros, por ordem cronológica
}


def periodos() -> dict[str, str]:
    """Os períodos com o rótulo na língua atual."""
    return {codigo: t(f"periodo_{codigo}") for codigo in PERIODOS}


def intervalo(periodo: str, agora: datetime) -> tuple[datetime, datetime]:
    """Devolve (início, fim) em hora local para um período. O fim é exclusivo."""
    hoje = datetime(agora.year, agora.month, agora.day)
    if periodo == "hoje":
        return hoje, hoje + timedelta(days=1)
    if periodo == "amanha":
        return hoje + timedelta(days=1), hoje + timedelta(days=2)
    if periodo == "fim_de_semana":
        # sexta às 18:00 até segunda às 00:00 (weekday: seg=0 ... dom=6)
        sexta = hoje + timedelta(days=(4 - hoje.weekday()) % 7)
        if hoje.weekday() >= 5:  # sábado ou domingo: o fim de semana é este
            sexta = hoje - timedelta(days=hoje.weekday() - 4)
        inicio = max(sexta + timedelta(hours=18), hoje)
        return inicio, sexta + timedelta(days=3)
    if periodo == "30_dias":
        return hoje, hoje + timedelta(days=30)
    if periodo == "tudo":  # pesquisa: tudo o que ainda não acabou, sem limite de datas
        return hoje, hoje + timedelta(days=3650)
    raise ValueError(f"Período desconhecido: {periodo}")


def normalizar(texto: str) -> str:
    """Minúsculas e sem acentos: 'Música' -> 'musica'."""
    sem_acentos = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in sem_acentos if not unicodedata.combining(c)).lower().strip()


def decorre_em(evento: Evento, inicio: datetime, fim: datetime) -> bool:
    """True se o evento acontece (pelo menos em parte) entre início e fim (hora local)."""
    ev_inicio = hora_local(evento.inicio)
    if evento.permanente:
        return ev_inicio < fim
    ev_fim = hora_local(evento.fim) if evento.fim else ev_inicio
    return ev_inicio < fim and ev_fim >= inicio


def _categorias(categoria) -> frozenset[str]:
    """Uma categoria (texto), várias (conjunto ou lista) ou nenhuma (None/vazio)."""
    if not categoria:
        return frozenset()
    return frozenset([categoria]) if isinstance(categoria, str) else frozenset(categoria)


def filtrar(
    eventos: list[Evento],
    periodo: str | None = None,
    categoria: str | Iterable[str] | None = None,
    texto: str = "",
    agora: datetime | None = None,
    entre: tuple[datetime, datetime] | None = None,
    so_gratis: bool = False,
    subcategoria: Iterable[str] | None = None,
) -> list[Evento]:
    """entre = (início, fim exclusivo) em hora local; tem prioridade sobre o período.
    categoria = uma ou várias: o evento entra se for de qualquer uma delas (união).
    so_gratis = só os eventos de entrada livre, por cima das categorias (interseção)."""
    agora = agora or agora_local()
    resultado = eventos
    if periodo and not entre:
        entre = intervalo(periodo, agora)
    if entre:
        inicio, fim = entre
        resultado = [e for e in resultado if decorre_em(e, inicio, fim)]
    escolhidas = _categorias(categoria)
    if escolhidas:  # união: basta o evento ser de uma das categorias escolhidas
        resultado = [e for e in resultado if e.categoria in escolhidas]
    subs = set(subcategoria or ())
    if subs:  # subcategorias (só com uma categoria escolhida): união, como as categorias
        resultado = [e for e in resultado if (e.subcategoria or "outros") in subs]
    if so_gratis:
        resultado = [e for e in resultado if e_gratis(e)]
    palavras = normalizar(texto).split()
    if palavras:  # todas as palavras têm de aparecer, em qualquer campo e ordem
        resultado = [
            e
            for e in resultado
            if all(p in normalizar(f"{e.titulo} {e.local} {e.descricao or ''} {e.categoria}")
                   for p in palavras)
        ]
    return sorted(resultado, key=lambda e: e.inicio)


def agrupar_por_dia(eventos: list[Evento], desde: date | None = None,
                    a_decorrer_no_fim: bool = False) -> list[tuple[date | None, list[Evento]]]:
    """Agrupa por dia de início. Os que já começaram (ex.: exposições) ficam no
    primeiro dia do período (desde), em vez de num dia que já passou.
    Com a_decorrer_no_fim (vista "Tudo"), ficam antes num grupo final (dia None),
    para não taparem os próximos dias."""
    grupos: dict[date, list[Evento]] = {}
    decorrer: list[Evento] = []
    for ev in sorted(eventos, key=lambda e: e.inicio):
        dia = hora_local(ev.inicio).date()
        if desde and dia < desde:
            if a_decorrer_no_fim:
                decorrer.append(ev)
                continue
            dia = desde
        grupos.setdefault(dia, []).append(ev)
    resultado: list[tuple[date | None, list[Evento]]] = [
        (dia, sorted(lista, key=lambda e: _ordem_no_dia(e, dia)))
        for dia, lista in sorted(grupos.items())]
    if decorrer and desde:
        resultado.append((None, sorted(decorrer, key=lambda e: _ordem_no_dia(e, desde))))
    return resultado


def ordem_da_lista(eventos: list[Evento], desde: date,
                   a_decorrer_no_fim: bool = False) -> list[Evento]:
    """A ordem em que os eventos aparecem no ecrã (para o "Ver mais" cortar no sítio certo)."""
    return [ev for _, lista in agrupar_por_dia(eventos, desde, a_decorrer_no_fim)
            for ev in lista]


def _ordem_no_dia(evento: Evento, dia: date) -> tuple:
    """Primeiro o que começa nesse dia (por hora); depois o que já estava a decorrer
    (exposições, feiras), a acabar mais cedo primeiro; as permanentes no fim."""
    inicio = hora_local(evento.inicio)
    if inicio.date() >= dia:
        return (0, inicio.time(), evento.titulo)
    if evento.permanente or not evento.fim:
        return (2, inicio.time(), evento.titulo)
    return (1, hora_local(evento.fim), evento.titulo)


def a_decorrer(evento: Evento, hoje: date) -> bool:
    """Começou antes de hoje e ainda não acabou (exposição, feira, festival...)."""
    return hora_local(evento.inicio).date() < hoje and (
        evento.permanente or (evento.fim is not None and hora_local(evento.fim).date() >= hoje))


def _data_curta(dia: date, hoje: date) -> str:
    texto = t("dia_mes", dia=dia.day, mes=i18n.mes(dia.month))
    if dia.year == hoje.year:
        return texto
    return f"{texto} {dia.year}" if i18n.idioma() == "en" else f"{texto} de {dia.year}"


def quando(evento: Evento, hoje: date) -> str:
    """Linha da data no detalhe. Ex.: 'Sábado, 6 de dezembro, 21:30',
    'A decorrer até 31 de dezembro', 'De 5 a 8 de dezembro'."""
    inicio = hora_local(evento.inicio)
    if evento.permanente:
        return t("permanente") if a_decorrer(evento, hoje) else (
            t("a_partir_de", data=_data_curta(inicio.date(), hoje)))
    fim = hora_local(evento.fim) if evento.fim else None
    if fim and fim.date() > inicio.date():
        if inicio.date() < hoje:
            return t("a_decorrer_ate", data=_data_curta(fim.date(), hoje))
        texto = formatar_intervalo(inicio.date(), fim.date())
        return texto + (f", {inicio:%H:%M}" if (inicio.hour, inicio.minute) != (0, 0) else "")
    return f"{formatar_dia(inicio.date(), hoje)}, {formatar_hora(evento)}"


# ---------------------------------------------------------------------------
# Formatação (português ou inglês, conforme a língua escolhida; ver i18n.py)
# ---------------------------------------------------------------------------

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


def _dia_completo(dia: date) -> str:
    return t("dia_semana_mes", semana=i18n.dia_semana(dia.weekday()).capitalize(),
             dia=dia.day, mes=i18n.mes(dia.month))


def formatar_dia(dia: date, hoje: date) -> str:
    if dia == hoje:
        return t("hoje")
    if dia == hoje + timedelta(days=1):
        return t("amanha")
    return _dia_completo(dia)


def formatar_intervalo(inicio: date, fim: date, curto: bool = False) -> str:
    """Título das datas escolhidas no calendário. curto=True para a pílula: '24/11 – 30/11'."""
    if curto:
        return f"{inicio.day}/{inicio.month}" + (
            "" if fim == inicio else f" – {fim.day}/{fim.month}")
    if fim == inicio:
        return _dia_completo(inicio)
    if (inicio.year, inicio.month) == (fim.year, fim.month):
        return t("intervalo_mes", inicio=inicio.day, fim=fim.day, mes=i18n.mes(fim.month))
    return t("intervalo_meses", inicio=inicio.day, mes1=i18n.mes(inicio.month)[:3],
             fim=fim.day, mes2=i18n.mes(fim.month)[:3])


def formatar_hora(evento: Evento) -> str:
    inicio = hora_local(evento.inicio)
    texto = f"{inicio:%H:%M}"
    if evento.permanente:
        return f"{texto} · {t('fim_na')}"
    if evento.fim:
        fim = hora_local(evento.fim)
        if fim.date() == inicio.date():
            texto += f"–{fim:%H:%M}"
        elif (inicio.hour, inicio.minute) == (0, 0):  # vários dias sem hora: só o fim
            texto = f"{t('ate')} {fim.day}/{fim.month}"
        else:
            texto += f" {t('ate')} {fim.day}/{fim.month}"
    return texto


def resumo(evento: Evento, hoje: date) -> str:
    """Ex.: 'Amanhã · 21:30 · Sala Exemplo'."""
    if a_decorrer(evento, hoje):
        return f"{t('a_decorrer')} · {formatar_hora(evento)} · {evento.local}"
    dia = formatar_dia(hora_local(evento.inicio).date(), hoje)
    return f"{dia} · {formatar_hora(evento)} · {evento.local}"


# ---------------------------------------------------------------------------
# FASE 4: links para mapa, calendário e partilha
# ---------------------------------------------------------------------------


# Bilheteiras: quando o link do evento é de uma destas, o botão diz "Comprar bilhete"
BILHETEIRAS = ("ticketline.pt", "bol.pt", "blueticket.meo.pt", "blueticket.pt", "feverup.com",
               "3cket.com", "eventbrite.", "seetickets.", "ticketmaster.", "bilheteira",
               "shotgun.live", "xceed.me", "dice.fm")


def e_bilheteira(url: str | None) -> bool:
    """True se o link for de uma bilheteira (ex.: tagv.bol.pt, ticketline.pt)."""
    if not url:
        return False
    dominio = urlparse(url).netloc.lower()
    return any(b in dominio for b in BILHETEIRAS)


def url_mapa(evento: Evento, cidade: str) -> str:
    consulta = f"{evento.local}, {cidade}" if cidade else evento.local
    return "https://www.google.com/maps/search/?api=1&query=" + quote(consulta)


def url_calendario(evento: Evento, cidade: str = "") -> str:
    """Link 'Adicionar ao Google Calendar' (datas em UTC)."""
    fmt = "%Y%m%dT%H%M%SZ"
    fim = evento.fim or evento.inicio + timedelta(hours=2)
    params = {
        "action": "TEMPLATE",
        "text": evento.titulo,
        "dates": f"{evento.inicio.astimezone(UTC):{fmt}}/{fim.astimezone(UTC):{fmt}}",
        "location": f"{evento.local}, {cidade}" if cidade else evento.local,
        "details": t("mais_info", url=evento.url),
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(params)


def ja_passou(evento: Evento, agora: datetime | None = None) -> bool:
    """Terminou (ou, sem hora de fim, começou há mais de 12 horas). Permanentes nunca."""
    if evento.permanente:
        return False
    agora = agora or agora_local()  # hora de Lisboa, sem fuso (como hora_local)
    if agora.tzinfo is not None:
        agora = hora_local(agora)
    fim = hora_local(evento.fim or evento.inicio + timedelta(hours=12))
    return fim < agora


def texto_partilha(evento: Evento, nome_app: str, url_site: str = "") -> str:
    """Com url_site, o link abre o evento na própria app (ex.: myowncity.net/evento/123)."""
    dia = _dia_completo(hora_local(evento.inicio).date())
    link = f"{url_site.rstrip('/')}/evento/{evento.id}" if url_site else evento.url
    return (
        f"{evento.titulo}\n{dia}, {formatar_hora(evento)} · {evento.local}\n"
        f"{link}\n\n{t('vi_no', nome=nome_app)}"
    )


# ----- Ideias do Palcus: filtro "Grátis" e "Reportar um erro" -----
_GRATIS = ("gratuit", "gratis", "entrada livre", "entrada gratuita", "acesso livre",
           "free", "sem custo")


MAX_DESTAQUES = 3


def escolher_destaques(ids: list[int], eventos: list[Evento], agora: datetime | None = None,
                       categoria: str | Iterable[str] | None = None, so_gratis: bool = False,
                       maximo: int = MAX_DESTAQUES) -> list[Evento]:
    """Os eventos patrocinados a mostrar, pela ordem da tabela `destaques`.

    Só os que a app conhece (publicados), que ainda não passaram e que respeitam os
    filtros de categoria e Grátis. O período não conta: um destaque da próxima semana
    aparece também em "Hoje". Sem repetidos e no máximo `maximo`.
    """
    por_id = {e.id: e for e in eventos}
    escolhidos: list[Evento] = []
    for evento_id in ids:
        ev = por_id.get(evento_id)
        if ev is None or ev in escolhidos or ja_passou(ev, agora):
            continue
        if _categorias(categoria) and ev.categoria not in _categorias(categoria):
            continue
        if so_gratis and not e_gratis(ev):
            continue
        escolhidos.append(ev)
        if len(escolhidos) == maximo:
            break
    return escolhidos


def e_gratis(evento: Evento) -> bool:
    """'Gratuito', 'Entrada livre', 'Grátis', '0 €'... (mas não '0–3 €')."""
    preco = normalizar(evento.preco or "")
    if not preco:
        return False
    if any(p in preco for p in _GRATIS):
        return True
    return re.fullmatch(r"0+([.,]0+)?\s*(€|eur|euros?)?", preco) is not None


def url_reportar_erro(evento: Evento, contacto: str, url_site: str = "") -> str:
    """mailto: com o evento já identificado, para corrigirmos depressa."""
    link = f"{url_site.rstrip('/')}/evento/{evento.id}" if url_site else ""
    corpo = t("erro_corpo", titulo=evento.titulo, link=link)
    return f"mailto:{contacto}?" + urlencode(
        {"subject": t("erro_assunto", id=evento.id, titulo=evento.titulo), "body": corpo},
        quote_via=quote)
