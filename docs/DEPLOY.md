# Deploy e manutenção

## Pipelines (GitHub Actions)

| Workflow | Quando corre | O que faz |
|---|---|---|
| `ci.yml` | cada Pull Request e push no `dev` | ruff, pytest, ensaio offline do scraper |
| `deploy-web.yml` | merge no `main` | gera `secrets.json`, `flet publish`, publica no Pages (myowncity.net) |
| `deploy-dev.yml` | cada push no `dev` | publica o site de TESTE em dev.myowncity.net |
| `android-play.yml` | à mão | gera o `.aab` assinado para a Google Play (ver `docs/PLAY_STORE.md`) |
| `android.yml` | tag `v*` | gera o APK e junta-o à Release |
| `scraper.yml` | todos os dias às 04:17 UTC, ou à mão | recolhe eventos e grava no Supabase |

## Primeira configuração (Luis)

1. Supabase: SQL Editor → correr `supabase/01_schema.sql`, `02_rls.sql`, `03_seed.sql`.
2. Claude Console: criar duas chaves (desenvolvimento e produção) e um limite de gasto mensal.
3. GitHub → Settings → Secrets and variables → Actions: `SUPABASE_URL`,
   `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `ANTHROPIC_API_KEY` (produção).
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
