"""Lembretes dos eventos favoritos (notificações locais, versão 1.1).

Quando alguém guarda um evento (❤), o próprio telemóvel agenda os lembretes: não há
servidor nem dados pessoais a sair do telemóvel. Só na app (Android; iPhone quando a
app for publicada lá). No site não há lembretes.

Regras (decididas pelo Luis a 16 dez 2026):
- Evento de um dia: na véspera às 19:00 ("Amanhã às 21:30 · Salão Brazil") e no
  próprio dia, 3 h antes ("Hoje às 21:30 · ..."). Sem hora marcada: só a véspera.
- Evento de vários dias (exposição, feira): na véspera do início ("Começa amanhã") e
  na véspera do último dia ("Termina amanhã").
- Permanentes: só a véspera do início, se ainda não começou.

Este módulo só calcula o plano (lista de Lembrete); quem fala com o serviço de
notificações é o app.py. Assim tudo isto se testa sem telemóvel.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from agenda import desvio_lisboa, hora_local
from i18n import t

HORA_VESPERA = 19          # 19:00 da véspera
HORAS_ANTES = 3            # no próprio dia, 3 h antes
MAXIMO = 60                # o iPhone guarda no máximo 64 notificações agendadas
MARGEM = timedelta(minutes=1)

VESPERA, NO_DIA, TERMINA = 1, 2, 3
CANAL = "lembretes"
ICONE_ANDROID = "ic_stat_myowncity"  # android/res/drawable-*/ic_stat_myowncity.png


@dataclass(frozen=True)
class Lembrete:
    id: int                # evento.id * 4 + tipo: único e sempre o mesmo para o mesmo aviso
    quando: datetime       # em UTC (com fuso): o telemóvel converte para a hora dele
    titulo: str
    texto: str
    rota: str              # para onde a app vai quando se toca na notificação


def local_para_utc(local: datetime) -> datetime:
    """Hora de Lisboa (sem fuso) -> UTC. O inverso de agenda.hora_local."""
    aproximada = local.replace(tzinfo=UTC)
    return aproximada - desvio_lisboa(aproximada - timedelta(hours=1))


def _as_19(dia) -> datetime:
    return local_para_utc(datetime(dia.year, dia.month, dia.day, HORA_VESPERA))


def _onde(evento) -> str:
    return (evento.local or "").split(",")[0].strip()


def _texto(chave: str, evento, hora: str | None = None) -> str:
    texto = t(chave, hora=hora) if hora else t(chave + "_sem_hora")
    onde = _onde(evento)
    return f"{texto} · {onde}" if onde else texto


def do_evento(evento) -> list[Lembrete]:
    """Todos os lembretes de um evento, mesmo os que já passaram."""
    inicio = hora_local(evento.inicio)
    fim = hora_local(evento.fim) if evento.fim else None
    tem_hora = (inicio.hour, inicio.minute) != (0, 0)
    hora = f"{inicio:%H:%M}" if tem_hora else None
    rota = f"/evento/{evento.id}"
    varios_dias = bool(fim and fim.date() > inicio.date()) or evento.permanente

    def lembrete(tipo: int, quando: datetime, texto: str) -> Lembrete:
        return Lembrete(evento.id * 4 + tipo, quando, evento.titulo, texto, rota)

    vespera = inicio.date() - timedelta(days=1)
    if varios_dias:
        resultado = [lembrete(VESPERA, _as_19(vespera), _texto("lembrete_comeca", evento))]
        if fim and not evento.permanente:
            resultado.append(lembrete(TERMINA, _as_19(fim.date() - timedelta(days=1)),
                                      _texto("lembrete_termina", evento)))
        return resultado
    resultado = [lembrete(VESPERA, _as_19(vespera), _texto("lembrete_amanha", evento, hora))]
    if tem_hora:
        resultado.append(lembrete(NO_DIA, evento.inicio - timedelta(hours=HORAS_ANTES),
                                  _texto("lembrete_hoje", evento, hora)))
    return resultado


def planear(eventos, favoritos: set[int], agora_utc: datetime,
            maximo: int = MAXIMO) -> list[Lembrete]:
    """Os próximos lembretes dos favoritos, por ordem, sem os que já passaram."""
    limite = agora_utc + MARGEM
    todos = [lembrete for ev in eventos if ev.id in favoritos
             for lembrete in do_evento(ev) if lembrete.quando > limite]
    return sorted(todos, key=lambda lembrete: (lembrete.quando, lembrete.id))[:maximo]


def assinatura(plano: list[Lembrete]) -> str:
    """Muda sempre que o plano muda (hora, texto ou eventos): evita reagendar à toa."""
    return "|".join(f"{lembrete.id}@{lembrete.quando.isoformat()}#{lembrete.texto}"
                    for lembrete in plano)
