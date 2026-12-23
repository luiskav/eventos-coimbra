"""Programa principal do scraper (Fase 2, tarefas 2.7 e 2.8).

Uso:
  python -m scraper.run                          # todas as fontes ativas, grava no Supabase
  python -m scraper.run --fonte tagv             # só uma fonte
  python -m scraper.run --fonte tagv --ensaio    # NÃO grava; usa tests/fixtures/tagv.html
  python -m scraper.run --fonte exemplo --ensaio --offline
        # nem sequer chama o Claude: usa a resposta guardada em tests/fixtures/exemplo.json
  python -m scraper.run --fonte manual --ensaio
        # fonte do tipo "folha" (Google Sheet): lê tests/fixtures/manual.csv, sem Claude
  python -m scraper.run --fonte imagens
        # só vai buscar as imagens em falta (og:image) dos eventos atuais; sem Claude
  python -m scraper.run --fonte subcategorias
        # só classifica os eventos atuais sem subcategoria (scraper/classificar.py)
  python -m scraper.run --fonte instagram --ensaio --offline
        # fonte do tipo "instagram": contas em tests/fixtures/instagram.csv, publicações em
        # tests/fixtures/instagram_<conta>.json e eventos em tests/fixtures/instagram.json
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import yaml

from scraper import classificar, extract, fetch, folha, imagens, instagram, modalidades
from scraper.models import validar_eventos

RAIZ = Path(__file__).resolve().parent.parent
FONTES_PADRAO = RAIZ / "scraper" / "fontes.yaml"
FIXTURES = RAIZ / "tests" / "fixtures"
PAUSA_ENTRE_FONTES = 3  # segundos, para não sobrecarregar ninguém


def carregar_fontes(caminho: Path) -> tuple[str, list[dict]]:
    with caminho.open(encoding="utf-8") as f:
        dados = yaml.safe_load(f)
    return dados.get("cidade", ""), dados.get("fontes", [])


class ClaudeFalso:
    """Devolve a resposta guardada num JSON, como se fosse o Claude (modo --offline).

    No JSON, "{hoje+3}" é substituído pela data de daqui a 3 dias, para os
    exemplos estarem sempre no futuro.
    """

    def __init__(self, caminho: Path, hoje: date | None = None):
        self.caminho = caminho
        self.hoje = hoje or datetime.now(UTC).date()

    def extrair(self, **_):
        texto = datas_relativas(self.caminho.read_text(encoding="utf-8"), self.hoje)
        return extract.Resultado(eventos=json.loads(texto))


def datas_relativas(texto: str, hoje: date) -> str:
    """Nos ficheiros de teste, "{hoje+3}" passa a ser a data de daqui a 3 dias."""
    return re.sub(r"\{hoje\+(\d+)\}",
                  lambda m: (hoje + timedelta(days=int(m.group(1)))).isoformat(), texto)


def processar_fonte(fonte: dict, cidade: str, ensaio: bool, offline: bool,
                    armazem=None, cliente_http=None, agora: datetime | None = None) -> dict:
    agora = agora or datetime.now(UTC)
    registo = {"inicio": agora.isoformat(), "estado": "ok", "encontrados": 0, "validos": 0,
               "novos": 0, "tokens_entrada": 0, "tokens_saida": 0, "erro": None}
    base_url = fonte.get("url") or ""

    # Fonte manual (Google Sheet): sem Claude, as linhas já vêm organizadas
    if fonte.get("tipo") == "folha":
        resultado = ler_fonte_folha(fonte, ensaio, cliente_http, agora.date())
        base_url = fonte.get("link_padrao") or ""
        registo["encontrados"] = len(resultado.eventos)
        return _validar_e_gravar(resultado, registo, base_url, agora, ensaio, fonte, armazem,
                                 cliente_http)

    # Instagram (API oficial da Meta): uma chamada ao Claude por conta da folha de contas
    if fonte.get("tipo") == "instagram":
        resultado = ler_fonte_instagram(fonte, cidade, ensaio, offline, cliente_http, agora)
        registo["encontrados"] = len(resultado.eventos)
        registo["tokens_entrada"] = resultado.tokens_entrada
        registo["tokens_saida"] = resultado.tokens_saida
        return _validar_e_gravar(resultado, registo, "https://www.instagram.com/", agora,
                                 ensaio, fonte, armazem, cliente_http)

    # 1. obter o HTML
    guardado = FIXTURES / f"{fonte['id']}.html"
    if ensaio and guardado.exists():
        html = guardado.read_text(encoding="utf-8")
        base_url = base_url or "https://example.org/agenda/"
    else:
        if not base_url:
            raise fetch.ErroRecolha("Fonte sem URL")
        html = fetch.obter_pagina(base_url, cliente_http)

    # 2. limpar e 3. extrair com o Claude
    if fonte.get("seguir_links"):
        # a agenda não tem as datas (ex.: BOL): abre-se a página de cada evento
        texto, erros = fetch.textos_dos_eventos(
            html, base_url, fonte["seguir_links"], cliente_http,
            fonte.get("seletor_evento") or "", int(fonte.get("max_links") or fetch.MAX_LINKS))
        for erro in erros:
            print(f"  página de evento — {erro}")
        if not texto:
            raise fetch.ErroRecolha("Não encontrei links de eventos na agenda")
    else:
        texto = fetch.limpar_html(html, base_url, fonte.get("seletor") or "")
    argumentos = dict(texto=texto, fonte=fonte["nome"], hoje=agora.date().isoformat(),
                      cidade=cidade, categoria=fonte.get("categoria", "outro"),
                      nota=fonte.get("nota") or "")
    if offline:
        resultado = ClaudeFalso(FIXTURES / f"{fonte['id']}.json", agora.date()).extrair(
            **argumentos)
    else:
        resultado = extract.extrair_eventos(**argumentos)
    registo["encontrados"] = len(resultado.eventos)
    registo["tokens_entrada"] = resultado.tokens_entrada
    registo["tokens_saida"] = resultado.tokens_saida
    return _validar_e_gravar(resultado, registo, base_url, agora, ensaio, fonte, armazem,
                             cliente_http)


def ler_fonte_folha(fonte: dict, ensaio: bool, cliente_http,
                    hoje: date | None = None) -> extract.Resultado:
    """Lê a Google Sheet em CSV. Em ensaio usa tests/fixtures/<id>.csv, se existir.

    Não consulta o robots.txt: a folha é nossa e é lida pelo link de exportação.
    """
    texto = _csv_da_folha(fonte, ensaio, cliente_http, hoje)
    eventos, ignoradas = folha.ler_folha(texto, fonte.get("link_padrao") or "",
                                         bool(fonte.get("exige_aprovacao")))
    for motivo in ignoradas:
        print(f"  ignorada — {motivo}")
    return extract.Resultado(eventos=eventos)


def ler_fonte_instagram(fonte: dict, cidade: str, ensaio: bool, offline: bool,
                        cliente_http, agora: datetime) -> extract.Resultado:
    """Lê a folha de contas e, para cada conta, as publicações recentes (scraper/instagram.py).

    Uma conta com erro (não profissional, mudou de nome, ...) não pára as outras.
    """
    contas, ignoradas = instagram.ler_contas(_csv_da_folha(fonte, ensaio, cliente_http,
                                                           agora.date()))
    for motivo in ignoradas:
        print(f"  ignorada — {motivo}")
    token = os.environ.get("META_TOKEN", "")
    ig_id = str(fonte.get("ig_id") or "")
    if not ensaio and not token:
        raise fetch.ErroRecolha("Falta o META_TOKEN (GitHub Secrets)")
    total = extract.Resultado(eventos=[])
    for c in contas:
        guardado = FIXTURES / f"instagram_{c['conta']}.json"
        try:
            if ensaio and guardado.exists():
                posts = json.loads(datas_relativas(guardado.read_text(encoding="utf-8"),
                                                   agora.date()))
            elif ensaio:
                continue
            else:
                posts = instagram.publicacoes(cliente_http, ig_id, token, c["conta"])
        except instagram.ErroInstagram as erro:
            print(f"  instagram — {erro}")
            continue
        texto = instagram.texto_publicacoes(posts, agora)
        print(f"  @{c['conta']}: {len(posts)} publicações, "
              f"{texto.count('[link: ')} recentes")
        if not texto:
            continue
        argumentos = dict(texto=texto, fonte=f"Instagram @{c['conta']}",
                          hoje=agora.date().isoformat(), cidade=cidade,
                          categoria=c["categoria"] or fonte.get("categoria", "outro"),
                          nota=instagram.nota_da_conta(c, fonte.get("nota") or ""))
        if offline:
            r = ClaudeFalso(FIXTURES / f"{fonte['id']}.json", agora.date()).extrair(
                **argumentos)
        else:
            r = extract.extrair_eventos(**argumentos)
        total.eventos.extend(r.eventos)
        total.tokens_entrada += r.tokens_entrada
        total.tokens_saida += r.tokens_saida
    return total


def _csv_da_folha(fonte: dict, ensaio: bool, cliente_http, hoje: date | None = None) -> str:
    guardado = FIXTURES / f"{fonte['id']}.csv"
    if ensaio and guardado.exists():
        texto = datas_relativas(guardado.read_text(encoding="utf-8"),
                                hoje or datetime.now(UTC).date())
    else:
        if not fonte.get("url"):
            raise fetch.ErroRecolha("Fonte sem URL")
        try:
            resposta = cliente_http.get(folha.url_csv(fonte["url"]))
            resposta.raise_for_status()
        except Exception as erro:
            raise fetch.ErroRecolha(
                f"Não consegui ler a folha ({erro}). Está partilhada como "
                "'Qualquer pessoa com o link: Leitor'?") from erro
        if "text/html" in resposta.headers.get("content-type", ""):
            raise fetch.ErroRecolha("A folha pediu login: partilha-a como "
                                    "'Qualquer pessoa com o link: Leitor'")
        texto = resposta.text
    return texto


MAX_PAGINAS_DESPORTO = 15  # páginas de eventos abertas por fonte, no máximo


def completar_modalidades(eventos, base_url: str, cliente_http) -> None:
    """Garante a modalidade em todos os eventos de desporto (ver scraper/modalidades.py)."""
    abertas = 0
    for ev in eventos:
        if ev.categoria != "desporto":
            continue
        ev.modalidade = (modalidades.oficial(ev.modalidade)
                         or modalidades.detetar(f"{ev.titulo} {ev.descricao or ''}"))
        if ev.modalidade or cliente_http is None or abertas >= MAX_PAGINAS_DESPORTO:
            continue
        if not ev.url or ev.url.rstrip("/") == base_url.rstrip("/"):
            continue  # sem página própria do evento
        abertas += 1
        try:
            html = fetch.obter_pagina(ev.url, cliente_http)
            ev.modalidade = modalidades.detetar(fetch.limpar_html(html, ev.url))
        except Exception as erro:  # a modalidade é uma ajuda, nunca um motivo para falhar
            print(f"  modalidade — não consegui abrir {ev.url}: {erro}")
        if not ev.modalidade:
            print(f"  modalidade — desconhecida: {ev.titulo}")


def _validar_e_gravar(resultado, registo: dict, base_url: str, agora: datetime, ensaio: bool,
                      fonte: dict, armazem, cliente_http=None) -> dict:
    # 4. validar
    validos, rejeitados = validar_eventos(resultado.eventos, base_url, agora)
    registo["validos"] = len(validos)
    completar_modalidades(validos, base_url, None if ensaio else cliente_http)
    for motivo in rejeitados:
        print(f"  rejeitado — {motivo}")

    # 5. gravar (ou só mostrar, em ensaio)
    if ensaio:
        for ev in validos:
            titulo = modalidades.com_modalidade(ev.titulo, ev.modalidade)
            print(f"  {ev.inicio:%Y-%m-%d %H:%M} UTC | {ev.categoria:<9} | "
                  f"{titulo} @ {ev.local}")
    else:
        source_id = armazem.garantir_fonte(fonte)
        registo["source_id"] = source_id
        registo["novos"] = armazem.gravar_eventos(
            source_id, validos, prioritaria=bool(fonte.get("prioritaria")),
            link_padrao=fonte.get("link_padrao") or "")
        for linha in getattr(armazem, "repetidos", []):
            print(f"  repetido — {linha}")
        for linha in getattr(armazem, "recusados", []):
            print(f"  recusado pela base de dados — {linha}")
    return registo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scraper de eventos com Claude")
    parser.add_argument("--fonte", help="id de uma fonte do fontes.yaml")
    parser.add_argument("--ensaio", action="store_true", help="não grava no Supabase")
    parser.add_argument("--offline", action="store_true",
                        help="não chama o Claude (usa tests/fixtures/<id>.json)")
    parser.add_argument("--fontes", type=Path, default=FONTES_PADRAO)
    args = parser.parse_args(argv)
    if args.offline and not args.ensaio:
        parser.error("--offline só pode ser usado com --ensaio")

    if args.fonte == "imagens":  # só preencher as imagens em falta (sem Claude, sem fontes)
        if args.ensaio:
            parser.error("--fonte imagens grava no Supabase; não usar com --ensaio")
        from scraper.store import Armazem

        armazem = Armazem(os.environ.get("SUPABASE_URL", ""),
                          os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""))
        with fetch.novo_cliente() as cliente_http:
            imagens.preencher_em_falta(armazem, cliente_http)
        return 0

    if args.fonte == "subcategorias":  # só classificar (Claude Haiku, sem fontes)
        if args.ensaio:
            parser.error("--fonte subcategorias grava no Supabase; não usar com --ensaio")
        from scraper.store import Armazem

        armazem = Armazem(os.environ.get("SUPABASE_URL", ""),
                          os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""))
        _subcategorias(armazem)
        return 0

    cidade, fontes = carregar_fontes(args.fontes)
    if args.fonte:
        fontes = [f for f in fontes if f["id"] == args.fonte]
        if not fontes:
            parser.error(f"Fonte desconhecida: {args.fonte}")
    else:
        fontes = [f for f in fontes if f.get("ativa")]
    if not fontes:
        print("Nenhuma fonte ativa. Ativa pelo menos uma no fontes.yaml.")
        return 0

    armazem = None
    if not args.ensaio:
        from scraper.store import Armazem

        armazem = Armazem(os.environ.get("SUPABASE_URL", ""),
                          os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""))
        # fontes prioritárias (sugestões aprovadas): os eventos que corrigiram ficam protegidos
        _, todas = carregar_fontes(args.fontes)
        armazem.fontes_prioritarias = {armazem.garantir_fonte(f) for f in todas
                                       if f.get("prioritaria")}

    falhas = 0
    with fetch.novo_cliente() as cliente_http:
        for i, fonte in enumerate(fontes):
            if i and not args.ensaio:
                time.sleep(PAUSA_ENTRE_FONTES)
            print(f"[{fonte['id']}] {fonte['nome']}")
            try:
                registo = processar_fonte(fonte, cidade, args.ensaio, args.offline,
                                          armazem, cliente_http)
            except Exception as erro:  # uma fonte com erro não pára as outras
                falhas += 1
                registo = {"estado": "erro", "erro": f"{type(erro).__name__}: {erro}"[:500]}
                print(f"  ERRO: {registo['erro']}")
            registo["fim"] = datetime.now(UTC).isoformat()
            print(f"  encontrados={registo.get('encontrados', 0)} "
                  f"validos={registo.get('validos', 0)} novos={registo.get('novos', 0)} "
                  f"tokens={registo.get('tokens_entrada', 0)}/{registo.get('tokens_saida', 0)}")
            if armazem is not None:
                if "source_id" not in registo:
                    try:
                        registo["source_id"] = armazem.garantir_fonte(fonte)
                    except Exception:
                        continue
                armazem.registar_execucao(registo)

        if armazem is not None:  # no fim: imagens em falta (eventos antigos e novos)
            try:
                imagens.preencher_em_falta(armazem, cliente_http)
            except Exception as erro:  # nunca faz falhar a execução
                print(f"[imagens] ERRO: {erro}")
            _subcategorias(armazem)
            if not args.fonte:
                _avisar_fontes_vazias(armazem, fontes)

    return 1 if falhas == len(fontes) else 0


def _avisar_fontes_vazias(armazem, fontes: list[dict]) -> None:
    """Fontes que há 7 dias não trazem nenhum evento (ex.: a página mudou ou carrega
    por JavaScript). Aparecem no registo e como aviso no resumo da execução no GitHub."""
    try:
        ids = {armazem.garantir_fonte(f): f["nome"] for f in fontes}
        vazias = [ids[i] for i in armazem.fontes_vazias() if i in ids]
    except Exception as erro:  # nunca faz falhar a execução
        print(f"[fontes vazias] ERRO: {erro}")
        return
    for nome in vazias:
        print(f"AVISO: fonte vazia há 7 dias — {nome}")
        print(f"::warning title=Fonte vazia há 7 dias::{nome}")


def _subcategorias(armazem) -> None:
    """No fim de cada recolha: subcategoria dos eventos que ainda não a têm."""
    try:
        resumo = classificar.classificar(armazem)
    except Exception as erro:  # nunca faz falhar a execução
        print(f"[subcategorias] ERRO: {type(erro).__name__}: {erro}")
        return
    print(f"[subcategorias] classificados={resumo.classificados} "
          f"mudaram_categoria={resumo.mudaram_categoria} "
          f"tokens={resumo.tokens_entrada}/{resumo.tokens_saida}")
    for erro in resumo.erros:
        print(f"  ERRO: {erro}")


if __name__ == "__main__":
    sys.exit(main())
