"""Línguas da interface: português (pt) e inglês (en).

Só a interface muda de língua: os eventos (títulos, descrições, locais) ficam como
vieram das fontes. A língua escolhida fica no dispositivo (como os favoritos) e,
na primeira visita, segue a língua do telemóvel ou do browser.

Uso:  from i18n import t;  t("hoje")  ->  "Hoje" ou "Today"
Para acrescentar um texto: uma chave nova em TEXTOS["pt"] e em TEXTOS["en"].
"""

IDIOMAS = ("pt", "en")
CHAVE_PREFERENCIA = "eventos.idioma"

_atual = "pt"


def idioma() -> str:
    return _atual


def definir(codigo: str) -> str:
    """Muda a língua da interface. Qualquer coisa que não seja 'en' fica 'pt'."""
    global _atual
    _atual = "en" if (codigo or "").lower().startswith("en") else "pt"
    return _atual


def a_partir_do_dispositivo(codigos: list[str]) -> str:
    """Primeira visita: português se o dispositivo estiver em português, senão inglês."""
    for codigo in codigos:
        if codigo:
            return "pt" if codigo.lower().startswith("pt") else "en"
    return "pt"


def t(chave: str, **valores) -> str:
    texto = TEXTOS[_atual].get(chave) or TEXTOS["pt"][chave]
    return texto.format(**valores) if valores else texto


DIAS = {
    "pt": ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}
MESES = {
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
           "setembro", "outubro", "novembro", "dezembro"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"],
}


def dia_semana(numero: int) -> str:
    return DIAS[_atual][numero]


def mes(numero: int) -> str:
    """numero: 1 a 12."""
    return MESES[_atual][numero - 1]


TEXTOS: dict[str, dict[str, str]] = {
    "pt": {
        # navegação
        "nav_agenda": "Agenda", "nav_favoritos": "Eventos",
        "nav_spots": "Spots", "nav_sobre": "Sobre",
        # agenda
        "periodo_hoje": "Hoje", "periodo_amanha": "Amanhã",
        "periodo_fim_de_semana": "Fim de semana",
        "periodo_30_dias": "Próximos 30 dias", "periodo_tudo": "Tudo",
        "titulo_tudo": "Tudo o que vem aí", "limpar_filtros": "Limpar filtros",
        "nova_versao": "Há uma nova versão da app. Toca para atualizar.",
        "titulo_hoje": "Hoje em {cidade}", "titulo_amanha": "Amanhã em {cidade}",
        "titulo_fim_de_semana": "Este fim de semana",
        "comprar_bilhete": "Comprar bilhete",
        "titulo_30_dias": "Próximos 30 dias",
        "titulo_pesquisa": "Resultados para «{texto}»",
        "datas": "Datas", "gratis": "Grátis",
        "pesquisar": "Pesquisar evento ou local", "limpar_pesquisa": "Apagar pesquisa",
        "calendario_ajuda": "Escolhe as datas", "calendario_ok": "Ver eventos",
        "calendario_cancelar": "Cancelar", "calendario_inicio": "Início",
        "calendario_fim": "Fim",
        "sem_ligacao": "Sem ligação: a mostrar eventos de exemplo.",
        "ver_mais": "Ver mais ({n})", "sem_eventos": "Não há eventos para estes filtros.",
        "mudar_lingua": "Mudar a língua",
        # datas
        "hoje": "Hoje", "amanha": "Amanhã", "dia_mes": "{dia} de {mes}",
        "dia_semana_mes": "{semana}, {dia} de {mes}",
        "intervalo_mes": "De {inicio} a {fim} de {mes}",
        "intervalo_meses": "De {inicio} de {mes1} a {fim} de {mes2}",
        "ate": "até", "ate_bloco": "ATÉ ", "fim_na": "fim: N/A",
        "a_decorrer": "A decorrer", "a_decorrer_ate": "A decorrer até {data}",
        "permanente": "Em exposição permanente", "a_partir_de": "A partir de {data}",
        # cartões e detalhe
        "guardar_favorito": "Guardar nos favoritos",
        "remover_favorito": "Remover dos favoritos", "favorito": "Favorito",
        "ja_aconteceu": "Este evento já aconteceu.", "ver_na_fonte": "Ver na fonte",
        "mapa": "Mapa", "calendario": "Calendário", "partilhar": "Partilhar",
        "confirma_fonte": "Confirma sempre data, hora e preço na fonte.",
        "reportar_erro": "Reportar um erro", "evento_nao_existe": "Este evento já não existe.",
        "mais_info": "Mais informação: {url}", "vi_no": "Vi no {nome}",
        "erro_assunto": "Erro no evento #{id} – {titulo}",
        "erro_corpo": ("Olá! Encontrei um erro neste evento:\n\n{titulo}\n{link}\n\n"
                       "O que está errado (data, hora, local, preço, outro)?\n\n"),
        # favoritos
        "favoritos_titulo": "Os meus eventos",
        # os meus spots (locais favoritos)
        "spots_titulo": "Os meus spots",
        "spots_vazio": ("Ainda não tens spots.\nAbre um evento e toca em «Seguir spot» no "
                        "local, ou escolhe um dos sugeridos aqui em baixo."),
        "spot_eventos": "{n} eventos para vir", "spot_sem_eventos": "Sem eventos para já",
        "spot_novos": "{n} novos", "spot_novo": "1 novo",
        # lembretes dos favoritos (notificações, só na app)
        "lembrete_amanha": "Amanhã às {hora}", "lembrete_amanha_sem_hora": "Amanhã",
        "lembrete_hoje": "Hoje às {hora}", "lembrete_hoje_sem_hora": "Hoje",
        "lembrete_comeca_sem_hora": "Começa amanhã",
        "lembrete_termina_sem_hora": "Termina amanhã",
        "lembretes_titulo": "Lembretes dos favoritos",
        "lembretes_ajuda": ("Na véspera às 19:00 e 3 h antes de cada evento que guardares. "
                            "Exposições e feiras: no início e na véspera de terminarem."),
        "lembretes_negados": ("Sem autorização para notificações: ativa-as nas definições "
                              "do telemóvel para receberes os lembretes."),
        "lembretes_testar": "Testar notificação",
        "lembretes_teste_titulo": "My Own City",
        "lembretes_teste_texto": "As notificações estão a funcionar.",
        "lembretes_diagnostico": ("Autorização: {autorizado} · Lembretes agendados: "
                                  "{pendentes}{erro}"),
        "sim": "sim", "nao": "não",
        "lembretes_canal": "Lembretes dos favoritos",
        "lembretes_canal_desc": "Avisos antes dos eventos que guardaste",
        "seguir_spot": "Seguir spot", "a_seguir_spot": "A seguir",
        "deixar_spot": "Deixar de seguir",
        "spot_guardado": "{nome} está nos teus spots",
        "spot_retirado": "{nome} saiu dos teus spots",
        "spots_sugeridos": "Spots com mais eventos",
        "spots_sugeridos_ajuda": "Toca para seguir e ver aqui o que lá vai acontecer.",
        "ver_todos_spot": "Ver todos ({n})", "ver_menos": "Ver menos",
        "favoritos_vazio": ("Ainda não guardaste eventos.\n"
                            "Toca no coração de um evento para o guardar aqui."),
        # sobre
        "partilhar_app": "Partilhar", "sugerir": "Sugerir um evento",
        "sugerir_assunto": "Sugestão de evento", "contacto": "Contacto",
        "privacidade": "Política de privacidade", "termos": "Termos de utilização",
        "atualizar": "Atualizar eventos",
        "projeto_de": "Um projeto {marca}",
        "em_destaque": "Em destaque", "patrocinado": "Patrocinado",
        "versao": "Versão {versao} · {n} eventos (origem: {origem})",
        "aviso_fonte": ("A informação vem dos sites das salas e entidades. "
                        "Confirma sempre na fonte antes de saíres de casa. "
                        "És responsável por uma fonte e queres corrigir ou retirar "
                        "conteúdo? Contacta-nos."),
        "texto_copiado": "Texto copiado. Já podes colar.",
        # faixa "Instala a app" (site, Android)
        "faixa_app_titulo": "My Own City para Android",
        "faixa_app_texto": "Mais rápida, com os teus favoritos à mão.",
        "faixa_app_instalar": "Instalar", "faixa_app_fechar": "Fechar",
        # arranque
        "a_preparar": "A preparar a agenda…",
    },
    "en": {
        "nav_agenda": "Events", "nav_favoritos": "Saved",
        "nav_spots": "Spots", "nav_sobre": "About",
        "periodo_hoje": "Today", "periodo_amanha": "Tomorrow",
        "periodo_fim_de_semana": "Weekend",
        "periodo_30_dias": "Next 30 days", "periodo_tudo": "All",
        "titulo_tudo": "Everything coming up", "limpar_filtros": "Clear filters",
        "nova_versao": "A new version of the app is available. Tap to update.",
        "titulo_hoje": "Today in {cidade}", "titulo_amanha": "Tomorrow in {cidade}",
        "titulo_fim_de_semana": "This weekend",
        "comprar_bilhete": "Buy tickets",
        "titulo_30_dias": "Next 30 days",
        "titulo_pesquisa": "Results for “{texto}”",
        "datas": "Dates", "gratis": "Free",
        "pesquisar": "Search events or venues", "limpar_pesquisa": "Clear search",
        "calendario_ajuda": "Choose the dates", "calendario_ok": "Show events",
        "calendario_cancelar": "Cancel", "calendario_inicio": "Start",
        "calendario_fim": "End",
        "sem_ligacao": "Offline: showing sample events.",
        "ver_mais": "Show more ({n})", "sem_eventos": "No events match these filters.",
        "mudar_lingua": "Change language",
        "hoje": "Today", "amanha": "Tomorrow", "dia_mes": "{dia} {mes}",
        "dia_semana_mes": "{semana}, {dia} {mes}",
        "intervalo_mes": "{inicio}–{fim} {mes}",
        "intervalo_meses": "{inicio} {mes1} – {fim} {mes2}",
        "ate": "until", "ate_bloco": "TO ", "fim_na": "no end date",
        "a_decorrer": "On now", "a_decorrer_ate": "On until {data}",
        "permanente": "Permanent exhibition", "a_partir_de": "From {data}",
        "guardar_favorito": "Save", "remover_favorito": "Remove from saved",
        "favorito": "Saved",
        "ja_aconteceu": "This event has already happened.", "ver_na_fonte": "Event website",
        "mapa": "Map", "calendario": "Calendar", "partilhar": "Share",
        "confirma_fonte": "Always check the date, time and price at the source.",
        "reportar_erro": "Report an error", "evento_nao_existe": "This event no longer exists.",
        "mais_info": "More info: {url}", "vi_no": "Found on {nome}",
        "erro_assunto": "Error in event #{id} – {titulo}",
        "erro_corpo": ("Hi! I found an error in this event:\n\n{titulo}\n{link}\n\n"
                       "What is wrong (date, time, venue, price, other)?\n\n"),
        "favoritos_titulo": "My events",
        "spots_titulo": "My spots",
        "spots_vazio": ("You don't have any spots yet.\nOpen an event and tap «Follow spot» "
                        "on the venue, or pick one of the suggestions below."),
        "spot_eventos": "{n} upcoming events", "spot_sem_eventos": "No events for now",
        "spot_novos": "{n} new", "spot_novo": "1 new",
        "lembrete_amanha": "Tomorrow at {hora}", "lembrete_amanha_sem_hora": "Tomorrow",
        "lembrete_hoje": "Today at {hora}", "lembrete_hoje_sem_hora": "Today",
        "lembrete_comeca_sem_hora": "Starts tomorrow",
        "lembrete_termina_sem_hora": "Ends tomorrow",
        "lembretes_titulo": "Reminders for saved events",
        "lembretes_ajuda": ("The evening before at 7 pm and 3 hours before each event you "
                            "save. Exhibitions and fairs: when they start and the day "
                            "before they end."),
        "lembretes_negados": ("Notifications are not allowed: turn them on in your phone "
                              "settings to get reminders."),
        "lembretes_testar": "Test notification",
        "lembretes_teste_titulo": "My Own City",
        "lembretes_teste_texto": "Notifications are working.",
        "lembretes_diagnostico": "Allowed: {autorizado} · Scheduled reminders: {pendentes}{erro}",
        "sim": "yes", "nao": "no",
        "lembretes_canal": "Reminders for saved events",
        "lembretes_canal_desc": "Alerts before the events you saved",
        "seguir_spot": "Follow spot", "a_seguir_spot": "Following",
        "deixar_spot": "Unfollow",
        "spot_guardado": "{nome} is now in your spots",
        "spot_retirado": "{nome} was removed from your spots",
        "spots_sugeridos": "Busiest spots",
        "spots_sugeridos_ajuda": "Tap to follow and see what's coming up there.",
        "ver_todos_spot": "See all ({n})", "ver_menos": "See less",
        "favoritos_vazio": ("You haven't saved any events yet.\n"
                            "Tap the heart on an event to keep it here."),
        "partilhar_app": "Share", "sugerir": "Suggest an event",
        "sugerir_assunto": "Event suggestion", "contacto": "Contact",
        "privacidade": "Privacy policy", "termos": "Terms of use",
        "atualizar": "Refresh events",
        "projeto_de": "A {marca} project",
        "em_destaque": "Featured", "patrocinado": "Sponsored",
        "versao": "Version {versao} · {n} events (source: {origem})",
        "aviso_fonte": ("Event information comes from the venues' own websites. "
                        "Always check the source before you head out. "
                        "Run one of these sources and want something corrected or "
                        "removed? Contact us."),
        "texto_copiado": "Text copied. You can paste it now.",
        # "Get the app" banner (website, Android)
        "faixa_app_titulo": "My Own City for Android",
        "faixa_app_texto": "Faster, with your favourites at hand.",
        "faixa_app_instalar": "Install", "faixa_app_fechar": "Close",
        "a_preparar": "Getting the events ready…",
    },
}
