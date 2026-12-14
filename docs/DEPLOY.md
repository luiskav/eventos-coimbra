# Deploy e manutenção

## Pipelines (GitHub Actions)

| Workflow | Quando corre | O que faz |
|---|---|---|
| `ci.yml` | cada Pull Request e push no `dev` | ruff, pytest, ensaio offline do scraper |
| `deploy-web.yml` | merge no `main` e depois de cada Scraper | gera `secrets.json`, `flet publish --no-cdn` + `scripts/pyodide_local.py`, publica no Pages (myowncity.net) |
| `deploy-dev.yml` | cada push no `dev` | publica o site de TESTE em dev.myowncity.net |
| `android-play.yml` | à mão | gera o `.aab` assinado para a Google Play (ver `docs/PLAY_STORE.md`) |
| `android.yml` | tag `v*` | gera o APK e junta-o à Release |
| `scraper.yml` | todos os dias às 04:17 UTC (lançado pelo Supabase), ou à mão | recolhe eventos e grava no Supabase |

## Recolha diária: quem lança o scraper

O agendamento do próprio GitHub (`schedule`) chega a atrasar mais de 15 horas. Por isso
o despertador principal é o **Supabase**: o `pg_cron` corre às 04:17 UTC a função
`privado.lancar_scraper()` (`supabase/11_despertador_scraper.sql`), que chama a API do
GitHub (`workflow_dispatch`) e o workflow arranca em segundos.

- Os dois `schedule` do GitHub (04:17 e 06:11 UTC) ficam como **rede de segurança**:
  o job `verificar` só deixa recolher se ainda não houver nenhuma execução de hoje
  (terminada com sucesso, em fila ou a correr). As execuções lançadas (Supabase ou
  "Run workflow") correm sempre.
- O token é um *fine-grained token* do GitHub (`supabase-lancar-scraper`): só o
  repositório `eventos-coimbra`, só **Actions: Read and write**, validade 1 ano. Está no
  **Vault do Supabase** com o nome `github_token_scraper` (nunca no repositório nem no chat).
- **Quando expirar** (a recolha deixa de começar às 04:17): gerar um novo com as mesmas
  permissões e, no SQL Editor:
  `select vault.update_secret(id, '<token novo>') from vault.secrets where name = 'github_token_scraper';`
- **Ver se correu** (SQL Editor):
  `select * from cron.job_run_details order by start_time desc limit 5;` e
  `select status_code, content, created from net._http_response order by id desc limit 5;`
  (204 = workflow lançado; 401/403 = token expirado ou sem permissão).
- **Lançar à mão pelo Supabase:** `select privado.lancar_scraper();`

## Site sem depender de CDNs

O site publica-se com `flet publish --no-cdn`: o Pyodide (o Python no browser), o
CanvasKit e as fontes são servidos pelo próprio myowncity.net, e não pelo jsDelivr (que
em dezembro de 2026 ficou instável e impedia a app de arrancar). O
`scripts/pyodide_local.py` junta à pasta `pyodide/` os pacotes de que o flet precisa
(msgpack, httpx e dependências; se o jsDelivr falhar na publicação, vai buscá-los à
release do Pyodide no GitHub) e corrige o `flet.pyodideUrl` para um URL absoluto.
Só o motor das animações Rive ainda vem do jsDelivr; se falhar, a app arranca na mesma.

## Primeira configuração (Luis)

1. Supabase: SQL Editor → correr `supabase/01_schema.sql`, `02_rls.sql`, `03_seed.sql`.
2. Claude Console: criar duas chaves (desenvolvimento e produção) e um limite de gasto mensal.
3. GitHub → Settings → Secrets and variables → Actions: `SUPABASE_URL`,
   `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `ANTHROPIC_API_KEY` (produção),
   `META_TOKEN` (Instagram, ver `docs/MANUAL.md` 4b).
5. Supabase: correr `supabase/11_despertador_scraper.sql` e guardar o token do GitHub no
   Vault (ver "Recolha diária: quem lança o scraper").
4. Settings → Pages → Source: GitHub Actions; Custom domain + Enforce HTTPS.

## Ambiente de teste (dev.myowncity.net)

Fluxo: upload para `dev` → ~5 min depois está em https://dev.myowncity.net (faixa amarela
"AMBIENTE DE TESTE", título "[TESTE]") → se estiver bem, PR `dev` → `main` → myowncity.net.
O site de teste usa os mesmos dados (só leitura), não entra no Google e não conta estatísticas.

Configuração (uma vez só):
1. GitHub → **New repository** → nome `myowncity-dev`, **Public**, marcar "Add a README".
2. GitHub → Settings (do teu perfil) → Developer settings → **Fine-grained tokens** →
   Generate new token: nome `myowncity-dev`, expiração 1 ano, *Only select repositories* →
   `myowncity-dev`, Permissions → Repository → **Contents: Read and write**. Copiar o token.
3. No repositório `eventos-coimbra` → Settings → Secrets → Actions → New secret
   `DEV_PAGES_TOKEN` = o token.
4. Cloudflare → myowncity.net → DNS → Add record: tipo **CNAME**, nome `dev`,
   destino `luiskav.github.io`, Proxy **desligado** (nuvem cinzenta).
5. Fazer um upload qualquer para `dev` (ou Actions → "Publicar site de teste (dev)" → Run).
6. No repositório `myowncity-dev` → Settings → Pages: Source *Deploy from a branch*,
   branch `gh-pages` / root. Custom domain: `dev.myowncity.net` → **Enforce HTTPS**
   (o certificado pode demorar até 1 hora).

O token expira: renovar no passo 2 e atualizar o Secret (o workflow falha quando expirar).
App Android: o equivalente é o **teste interno** da Play Store (gerar o `.aab` a partir do
`dev` e só promover para Produção depois de testado).

## Rotina semanal (15 min)

- Supabase → Table Editor → `scrape_runs`: há fontes com `estado = erro` ou `validos = 0`?
  Normalmente é o site que mudou: corre `--ensaio` para essa fonte.
- Ver 10 eventos ao acaso na app e comparar com a fonte.
- Evento errado: no Table Editor, mudar `estado` para `oculto` (o scraper não o volta a mostrar).
- Claude Console → Usage: o gasto está dentro do previsto?
- Log do Scraper, secção `[instagram]`: há contas com erro (conta pessoal, mudou de nome)?
  Corrige ou põe `não` na coluna Ativa da folha "My Own City – Instagram a seguir".

## Versões

```bash
git checkout main && git pull
git tag v1.0.0
git push origin v1.0.0     # gera o APK e a Release
```

## Antes do lançamento

- Apagar os eventos de exemplo: `delete from events where chave like 'exemplo|%';`
- Trocar `@o-teu-utilizador-github` no `CODEOWNERS`, o nome da empresa no `pyproject.toml`
  e o contacto no `scraper/fetch.py` e no `config.json`.
