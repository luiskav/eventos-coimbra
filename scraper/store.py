"""Gravação no Supabase com a chave service_role (Fase 2, tarefas 2.6 e 2.7).

Usa a API REST (PostgREST) diretamente com httpx: menos dependências e fácil
de testar com um servidor falso (httpx.MockTransport).
A chave service_role ignora o RLS: só existe nos Secrets do GitHub.
"""

from datetime import UTC, datetime, timedelta

import httpx

from scraper import modalidades, repetidos
from scraper.models import EventoExtraido
from scraper.normalize import chave_evento

CAMPOS_EXISTENTES = ("id,chave,titulo,inicio,fim,local,categoria,subcategoria,preco,"
                     "descricao,imagem,permanente,url,source_id")


class ErroArmazem(Exception):
    """Falha ao gravar no Supabase."""


class Armazem:
    def __init__(self, url: str, chave_service: str,
                 transporte: httpx.BaseTransport | None = None):
        if not url or not chave_service:
            raise ErroArmazem("Faltam SUPABASE_URL ou SUPABASE_SERVICE_ROLE_KEY")
        self.cliente = httpx.Client(
            base_url=url.rstrip("/") + "/rest/v1",
            headers={"apikey": chave_service, "Authorization": f"Bearer {chave_service}",
                     "Content-Type": "application/json"},
            timeout=30,
            transport=transporte,
        )
        # ids (tabela sources) das fontes prioritárias (ex.: sugestões aprovadas no
        # formulário). Um evento corrigido por uma delas fica com o source_id dela e as
        # outras fontes deixam de o poder alterar (só completar o que falte).
        self.fontes_prioritarias: set[int] = set()

    def _verificar(self, resposta: httpx.Response) -> httpx.Response:
        if resposta.status_code >= 400:
            # não imprimir cabeçalhos: os logs do Actions são públicos
            raise ErroArmazem(f"Supabase HTTP {resposta.status_code}: {resposta.text[:300]}")
        return resposta

    def garantir_fonte(self, fonte: dict) -> int:
        linha = {
            "codigo": fonte["id"],
            "nome": fonte["nome"],
            "url": fonte.get("url") or None,
            "categoria_padrao": fonte.get("categoria", "outro"),
            "ativa": bool(fonte.get("ativa", True)),
        }
        resposta = self._verificar(self.cliente.post(
            "/sources", params={"on_conflict": "codigo"}, json=[linha],
            headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        ))
        return int(resposta.json()[0]["id"])

    def chaves_existentes(self, source_id: int, agora: datetime | None = None) -> set[str]:
        agora = agora or datetime.now(UTC)
        desde = (agora - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        resposta = self._verificar(self.cliente.get(
            "/events",
            params={"select": "chave", "source_id": f"eq.{source_id}", "inicio": f"gte.{desde}"},
        ))
        return {linha["chave"] for linha in resposta.json()}

    @staticmethod
    def para_linha(ev: EventoExtraido, source_id: int) -> dict:
        return {
            # a chave usa o título sem a modalidade: assim, juntar a modalidade a um
            # evento que já existia atualiza-o em vez de criar outro
            "chave": chave_evento(ev.titulo, ev.inicio, ev.local),
            "titulo": modalidades.com_modalidade(ev.titulo, ev.modalidade),
            "inicio": ev.inicio.isoformat(),
            "fim": ev.fim.isoformat() if ev.fim else None,
            "local": ev.local,
            "categoria": ev.categoria,
            "preco": ev.preco,
            "descricao": ev.descricao,
            "url": ev.url,
            "imagem": ev.imagem,
            "permanente": ev.permanente,
            "source_id": source_id,
            # "estado" não vai: um evento ocultado à mão continua oculto
        }

    def eventos_atuais(self, agora: datetime | None = None) -> list[dict]:
        """Eventos de todas as fontes que ainda não passaram (para procurar repetidos)."""
        agora = agora or datetime.now(UTC)
        desde = (agora - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        resposta = self._verificar(self.cliente.get(
            "/events",
            params={"select": CAMPOS_EXISTENTES,
                    "or": f"(permanente.is.true,inicio.gte.{desde},fim.gte.{desde})"},
        ))
        return [linha for linha in resposta.json() if linha.get("titulo")]

    def gravar_eventos(self, source_id: int, eventos: list[EventoExtraido],
                       prioritaria: bool = False, link_padrao: str = "") -> int:
        """Grava os eventos e devolve quantos são novos.

        - Mesma chave: atualiza o evento (upsert), salvo se foi corrigido por uma fonte
          prioritária e esta não o é: aí só completa o que faltar.
        - Fonte prioritária (sugestões aprovadas) e evento parecido já existente
          (repetidos.mesmo_evento_sugerido): corrige-o com a data, hora, preço, link e
          descrição da sugestão, em vez de criar outro.
        - Provável repetido de um evento de outra fonte: não cria outro; só
          completa o que já existe com o que lhe faltar (preço, imagem, ...).
        Os repetidos ficam em self.repetidos, para o resumo da execução.
        """
        self.repetidos: list[str] = []
        self.recusados: list[str] = []  # linhas que a base de dados não aceitou
        if not eventos:
            return 0
        linhas = {}
        for ev in eventos:  # deduplicar dentro da mesma página
            linha = self.para_linha(ev, source_id)
            linhas[linha["chave"]] = linha
        existentes = self.chaves_existentes(source_id)
        atuais = self.eventos_atuais()
        chaves_atuais = {e["chave"] for e in atuais}

        por_chave = {e["chave"]: e for e in atuais}
        a_gravar = []
        for chave, linha in linhas.items():
            if chave in chaves_atuais:
                existente = por_chave[chave]
                if (not prioritaria and existente.get("source_id") != source_id
                        and existente.get("source_id") in self.fontes_prioritarias):
                    self._completar(existente, linha)  # corrigido à mão: não se mexe
                    continue
                a_gravar.append(linha)
                continue
            if prioritaria:
                igual = next((e for e in atuais
                              if repetidos.mesmo_evento_sugerido(linha, e)), None)
                if igual is not None:
                    self._corrigir(igual, linha, source_id, link_padrao)
                    continue
            igual = next((e for e in atuais if repetidos.provavel_repetido(linha, e)), None)
            if igual is None:
                a_gravar.append(linha)
                continue
            extra = repetidos.complemento(igual, linha)
            if extra:
                self._verificar(self.cliente.patch(
                    "/events", params={"id": f"eq.{igual['id']}"}, json=extra,
                    headers={"Prefer": "return=minimal"},
                ))
                igual.update(extra)
            self.repetidos.append(
                f"{linha['titulo']} = #{igual['id']} {igual['titulo']}"
                + (f" (completado: {', '.join(extra)})" if extra else ""))

        # Sem imagem na fonte, a coluna "imagem" não vai no pedido: assim não apaga a
        # imagem que o passo das imagens (imagens.py) já encontrou para esse evento.
        # (O PostgREST exige as mesmas colunas em todas as linhas: dois pedidos.)
        com_imagem = [linha for linha in a_gravar if linha.get("imagem")]
        sem_imagem = [{k: v for k, v in linha.items() if k != "imagem"}
                      for linha in a_gravar if not linha.get("imagem")]
        recusadas = set()
        for lote in (com_imagem, sem_imagem):
            if lote:
                recusadas |= self._gravar_lote(lote)
        return len({linha["chave"] for linha in a_gravar} - existentes - recusadas)

    def _gravar_lote(self, lote: list[dict]) -> set[str]:
        """Grava o lote de uma vez; se a base de dados recusar (HTTP 400, ex.: uma
        categoria que a tabela ainda não aceita), grava linha a linha e salta só as
        recusadas, em vez de perder a fonte inteira. Devolve as chaves recusadas."""
        def enviar(linhas):
            return self.cliente.post(
                "/events", params={"on_conflict": "chave"}, json=linhas,
                headers={"Prefer": "resolution=merge-duplicates,return=minimal"})

        resposta = enviar(lote)
        if resposta.status_code != 400 or len(lote) == 1:
            self._verificar(resposta)
            return set()
        recusadas = set()
        for linha in lote:
            r = enviar([linha])
            if r.status_code == 400:
                recusadas.add(linha["chave"])
                self.recusados.append(f"{linha['titulo']}: {r.text[:160]}")
            else:
                self._verificar(r)
        return recusadas

    def _completar(self, existente: dict, linha: dict) -> None:
        extra = repetidos.complemento(existente, linha)
        if extra:
            self._verificar(self.cliente.patch(
                "/events", params={"id": f"eq.{existente['id']}"}, json=extra,
                headers={"Prefer": "return=minimal"},
            ))
            existente.update(extra)
        self.repetidos.append(
            f"{linha['titulo']} = #{existente['id']} (corrigido por sugestão: não se altera"
            + (f"; completado: {', '.join(extra)})" if extra else ")"))

    def _corrigir(self, existente: dict, linha: dict, source_id: int, link_padrao: str) -> None:
        mudancas = repetidos.correcao(existente, linha, link_padrao)
        mudancas["source_id"] = source_id  # passa a ser protegido (ver fontes_prioritarias)
        self._verificar(self.cliente.patch(
            "/events", params={"id": f"eq.{existente['id']}"}, json=mudancas,
            headers={"Prefer": "return=minimal"},
        ))
        existente.update(mudancas)
        campos = [c for c in mudancas if c != "source_id"]
        self.repetidos.append(
            f"{linha['titulo']} = #{existente['id']} {existente['titulo']} (sugestão aprovada"
            + (f"; corrigido: {', '.join(campos)})" if campos else "; sem diferenças)"))

    def eventos_sem_imagem(self, agora: datetime | None = None) -> list[dict]:
        """Eventos atuais (de todas as fontes) sem imagem e com link (ver imagens.py)."""
        agora = agora or datetime.now(UTC)
        desde = agora.strftime("%Y-%m-%dT%H:%M:%SZ")
        resposta = self._verificar(self.cliente.get(
            "/events",
            params={"select": "id,url",
                    "or": f"(permanente.is.true,inicio.gte.{desde},fim.gte.{desde})",
                    "imagem": "is.null", "url": "not.is.null",
                    "order": "inicio.asc"},
        ))
        return [linha for linha in resposta.json() if linha.get("url")]

    def atualizar_evento(self, id_evento: int, mudancas: dict) -> None:
        """PATCH de alguns campos de um evento (ex.: subcategoria)."""
        self._verificar(self.cliente.patch(
            "/events", params={"id": f"eq.{int(id_evento)}"}, json=mudancas,
            headers={"Prefer": "return=minimal"},
        ))

    def definir_imagem(self, id_evento: int, imagem: str) -> None:
        """Só grava se o evento continuar sem imagem (nunca substitui uma existente)."""
        self._verificar(self.cliente.patch(
            "/events",
            params={"id": f"eq.{int(id_evento)}", "imagem": "is.null"},
            json={"imagem": imagem}, headers={"Prefer": "return=minimal"},
        ))

    def fontes_vazias(self, dias: int = 7, minimo: int = 5) -> list[int]:
        """source_id das fontes que, nos últimos `dias`, correram pelo menos `minimo`
        vezes e nunca encontraram um evento (ou só deram erro)."""
        desde = (datetime.now(UTC) - timedelta(days=dias)).isoformat()
        linhas = self._verificar(self.cliente.get(
            "/scrape_runs", params={"select": "source_id,encontrados",
                                    "inicio": f"gte.{desde}"})).json()
        execucoes, com_eventos = {}, set()
        for linha in linhas:
            execucoes[linha["source_id"]] = execucoes.get(linha["source_id"], 0) + 1
            if (linha.get("encontrados") or 0) > 0:
                com_eventos.add(linha["source_id"])
        return sorted(f for f, n in execucoes.items() if n >= minimo and f not in com_eventos)

    def registar_execucao(self, registo: dict) -> None:
        self._verificar(self.cliente.post(
            "/scrape_runs", json=[registo], headers={"Prefer": "return=minimal"},
        ))
