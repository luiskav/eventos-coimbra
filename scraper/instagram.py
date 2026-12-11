"""Publicações de Instagram das salas e organizadores (fonte do tipo "instagram").

A lista de contas a seguir é uma Google Sheet que o Luis mantém (entradas e saídas),
partilhada como "Qualquer pessoa com o link: Leitor". Cabeçalho (linha 1, qualquer
ordem; maiúsculas e acentos ignorados):

    Conta | Nome | Local | Categoria | Ativa | Notas

- Conta: o @ da conta (com ou sem @, ou o link do perfil). Obrigatória.
- Nome: nome da sala ou organizador (só para os registos).
- Local: sala habitual; ajuda o Claude quando a publicação não diz onde é.
- Categoria: categoria mais provável (musica, teatro, ...); vazia = a da fonte.
- Ativa: "não" para deixar de seguir sem apagar a linha; vazia = ativa.
- Notas: regra extra para o Claude (ex.: "só concertos com nome").

Para cada conta ativa, o scraper pede à API oficial da Meta (Business Discovery,
com o token META_TOKEN guardado nos GitHub Secrets) as publicações recentes e
passa os textos ao Claude, que extrai os eventos com data. Só funciona com contas
profissionais (Empresa ou Criador); as pessoais dão erro e são ignoradas.
"""

import csv
import io
import re
from datetime import UTC, datetime, timedelta

from scraper.normalize import normalizar

API = "https://graph.facebook.com/v27.0"
DIAS = 21          # só publicações das últimas 3 semanas
MAX_PUBLICACOES = 15
MAX_TEXTO = 2000   # caracteres por publicação

COLUNAS = {"conta": "conta", "instagram": "conta", "username": "conta", "user": "conta",
           "nome": "nome", "sala": "nome", "local": "local", "local habitual": "local",
           "categoria": "categoria", "ativa": "ativa", "ativo": "ativa",
           "notas": "nota", "nota": "nota"}
INATIVA = {"nao", "n", "no", "0", "false", "inativa", "pausa"}

NOTA_INSTAGRAM = (
    "Este texto não é uma página de agenda: são as publicações recentes da conta de "
    "Instagram @{conta}{nome}, cada uma com a data em que foi publicada. Extrai só os "
    "eventos anunciados com data concreta (ignora publicações sem evento, balanços, "
    "fotos de eventos que já passaram e sorteios). O ano que falta deduz-se da data da "
    "publicação. O url de cada evento é o [link: ...] da publicação que o anuncia. "
    "{local}Não há imagens: usa null em imagem.")


class ErroInstagram(Exception):
    pass


def conta_limpa(valor: str) -> str:
    """'@salao_brazil', 'instagram.com/salao_brazil/' ou 'salao_brazil' -> 'salao_brazil'."""
    valor = (valor or "").strip()
    m = re.search(r"instagram\.com/([\w.]+)", valor)
    if m:
        valor = m.group(1)
    valor = valor.lstrip("@").strip().strip("/")
    return valor if re.fullmatch(r"[\w.]{1,30}", valor) else ""


def ler_contas(texto_csv: str) -> tuple[list[dict], list[str]]:
    """Devolve as contas ativas da folha e os motivos das linhas ignoradas."""
    linhas = list(csv.reader(io.StringIO(texto_csv)))
    if not linhas:
        return [], ["folha vazia"]
    campos = [COLUNAS.get(normalizar(c).replace("-", " ").strip()) for c in linhas[0]]
    if "conta" not in campos:
        return [], ["falta a coluna Conta"]
    contas, ignoradas, vistas = [], [], set()
    for n, linha in enumerate(linhas[1:], start=2):
        dados = {c: (v or "").strip() for c, v in zip(campos, linha, strict=False) if c}
        if not any(dados.values()):
            continue
        conta = conta_limpa(dados.get("conta", ""))
        if not conta:
            ignoradas.append(f"linha {n}: conta inválida ({dados.get('conta', '')!r})")
            continue
        if normalizar(dados.get("ativa", "")) in INATIVA:
            continue
        if conta.lower() in vistas:
            ignoradas.append(f"linha {n}: @{conta} repetida")
            continue
        vistas.add(conta.lower())
        contas.append({"conta": conta, "nome": dados.get("nome", ""),
                       "local": dados.get("local", ""),
                       "categoria": normalizar(dados.get("categoria", "")),
                       "nota": dados.get("nota", "")})
    return contas, ignoradas


def publicacoes(cliente_http, ig_id: str, token: str, conta: str,
                limite: int = MAX_PUBLICACOES) -> list[dict]:
    """Publicações recentes de uma conta profissional, pela API oficial (Business Discovery).

    Os erros nunca mostram o pedido: o token vai nos parâmetros e os logs do Actions
    são públicos.
    """
    campos = (f"business_discovery.username({conta})"
              f"{{username,media.limit({limite}){{caption,timestamp,permalink}}}}")
    try:
        resposta = cliente_http.get(f"{API}/{ig_id}",
                                    params={"fields": campos, "access_token": token})
    except Exception as erro:
        raise ErroInstagram(f"@{conta}: sem ligação à API da Meta "
                            f"({type(erro).__name__})") from None
    try:
        dados = resposta.json()
    except ValueError:
        dados = {}
    if resposta.status_code >= 400 or "error" in dados:
        erro = dados.get("error") or {}
        mensagem = str(erro.get("message") or f"HTTP {resposta.status_code}")[:200]
        raise ErroInstagram(f"@{conta}: {mensagem}")
    media = (dados.get("business_discovery") or {}).get("media") or {}
    return list(media.get("data") or [])


def _data(valor: str) -> datetime | None:
    try:
        return datetime.strptime(valor, "%Y-%m-%dT%H:%M:%S%z")
    except (TypeError, ValueError):
        return None


def texto_publicacoes(posts: list[dict], agora: datetime, dias: int = DIAS) -> str:
    """As publicações recentes num texto para o Claude (a mais recente primeiro)."""
    limite = agora - timedelta(days=dias)
    blocos = []
    for p in posts:
        quando = _data(p.get("timestamp", ""))
        legenda = (p.get("caption") or "").strip()
        if not legenda or quando is None or quando < limite:
            continue
        blocos.append(f"Publicação de {quando.astimezone(UTC):%Y-%m-%d} "
                      f"[link: {p.get('permalink', '')}]\n{legenda[:MAX_TEXTO]}")
    return "\n\n---\n\n".join(blocos)


def nota_da_conta(c: dict, nota_fonte: str = "") -> str:
    nome = f" ({c['nome']})" if c.get("nome") else ""
    local = (f"Se a publicação não disser onde é, o local é \"{c['local']}\". "
             if c.get("local") else "")
    partes = [NOTA_INSTAGRAM.format(conta=c["conta"], nome=nome, local=local)]
    partes += [n for n in (c.get("nota"), nota_fonte) if n]
    return " ".join(partes)
