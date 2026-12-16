# Publicar o My Own City na Google Play

Guia completo, do código à app publicada. Conta de programador: organização (Sampaio
Cavaleiro Lda, D-U-N-S 449756804), por isso **não** é obrigatório o teste fechado com 12
testers durante 14 dias (essa regra só se aplica a contas pessoais).

| Dado fixo | Valor |
|---|---|
| Identificador da app | `net.myowncity.app` (nunca mudar depois de publicar) |
| Nome na loja | My Own City – Agenda Coimbra |
| Versão | `version` no `pyproject.toml` (= `versao` em `src/conf/config.json`) |
| Número interno (versionCode) | 100 + número da execução do workflow (sobe sozinho) |
| Android alvo | API 36 (Android 16), exigido a apps novas desde 31 ago 2026; o workflow confirma |
| Política de privacidade | https://myowncity.net/privacidade.html |
| Contacto | info@myowncity.net · https://myowncity.net |

---

## 1. Código no GitHub

Subir para `dev` e fazer merge para `main`:
- `pyproject.toml` (versão 1.0.0 e identificador `net.myowncity.app`)
- `src/conf/config.json` e `temas/coimbra/config.json` (versão 1.0.0 e link da loja)
- `.github/workflows/android-play.yml` (novo)
- `docs/PLAY_STORE.md` (este guia)

## 2. Secrets da assinatura (uma vez só)

No GitHub: **Settings → Secrets and variables → Actions → New repository secret**.
Os valores estão no ficheiro privado do Google Drive
"PRIVADO - My Own City - chave de upload Android.txt".

| Nome do Secret | Valor |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | o bloco grande, numa só linha |
| `ANDROID_KEYSTORE_PASSWORD` | a palavra-passe |
| `ANDROID_KEY_PASSWORD` | a mesma palavra-passe |
| `ANDROID_KEY_ALIAS` | `upload` |

É a **chave de upload**. A chave final que assina a app fica guardada pela Google
(Play App Signing). Se a de upload se perder ou for exposta, pede-se uma nova na Play
Console: **Testar e lançar → Integridade da app → Assinatura da app → Pedir reposição**.
Nunca a pôr no repositório.

## 3. Gerar o .aab

**Actions → "Google Play (.aab)" → Run workflow** (branch `main`). Demora 15–25 min.
No fim confirma sozinho: identificador `net.myowncity.app`, Android alvo ≥ 36 e
assinatura válida. O ficheiro fica em **Artifacts → my-own-city-aab** (descarregar e
descompactar: sai um `.aab`).

## 4. Criar a app na Play Console

**Página inicial → Criar app**
- Nome: `My Own City – Agenda Coimbra`
- Idioma predefinido: Português (Portugal) – pt-PT
- App ou jogo: **App** · Gratuita ou paga: **Gratuita**
- Aceitar as declarações (políticas e leis de exportação dos EUA)

## 5. Configurar a app (painel "Configurar a sua app")

| Secção | Resposta |
|---|---|
| Política de privacidade | `https://myowncity.net/privacidade.html` |
| Acesso à app | Todas as funcionalidades estão disponíveis sem acesso especial |
| Anúncios | **Não**, a app não contém anúncios |
| Classificação de conteúdo | ver 5.1 |
| Público-alvo | **18 anos ou mais** (evita as regras de apps para crianças; muitos eventos são noturnos). Não apela a crianças. |
| App de notícias | Não |
| Apps governamentais | Não |
| Funcionalidades financeiras | A app não tem funcionalidades financeiras |
| Saúde | A app não tem funcionalidades de saúde |
| Segurança dos dados | ver 5.2 |
| Eliminação de conta | Não se aplica: a app não tem contas |

### 5.1 Classificação de conteúdo (questionário IARC)

- Email: info@myowncity.net · Categoria: **Todos os outros tipos de apps** (ou "Referência,
  notícias ou educação", se aparecer como opção mais próxima)
- Violência, sexo, linguagem ofensiva, jogos de azar, drogas: **Não**
- Os utilizadores podem interagir ou trocar conteúdos dentro da app: **Não**
  (as sugestões de eventos vão por um formulário externo e são revistas antes de publicar)
- Partilha a localização do utilizador: **Não** · Compras digitais: **Não**
- Resultado esperado: PEGI 3 / Para todos

### 5.2 Segurança dos dados

- A app recolhe ou partilha dados do utilizador? **Não.**
  - Os favoritos ficam só no telemóvel; não há contas; não há estatísticas nem anúncios
    dentro da app (o Cloudflare Web Analytics é só no site).
  - A app só lê a lista pública de eventos (Supabase, HTTPS).
- Se o formulário pedir: dados encriptados em trânsito **Sim**; pedido de eliminação
  **não se aplica**.

## 6. Ficha da loja (Crescer → Presença na loja → Ficha principal)

Imagens (na pasta do Drive "My Own City – Play Store"):
- Ícone 512×512: `icone-512.png`
- Gráfico de destaque 1024×500: `grafico-destaque-1024x500.png` (PT) e `-EN` (inglês)
- Capturas de ecrã de telemóvel: 4 a 6, ver passo 7

Categoria: **Eventos** · Email: info@myowncity.net · Site: https://myowncity.net

### Português (pt-PT)

**Nome (máx. 30):** My Own City – Agenda Coimbra

**Descrição breve (máx. 80):**
Concertos, teatro, desporto e tudo o que se passa em Coimbra, num só sítio.

**Descrição completa:**

Quem disse que não se passa nada em Coimbra?

O My Own City junta num só sítio a agenda da cidade: concertos, teatro, stand-up,
exposições, cinema, desporto, gastronomia, feiras, atividades para famílias e muito mais.
Em vez de saltar entre dezenas de sites, páginas e redes sociais, abres a app e vês o que
há hoje, este fim de semana ou no próximo mês.

O QUE PODES FAZER
• Ver a agenda por dia, fim de semana ou mês
• Filtrar por categoria: Música, Teatro, Cinema, Desporto, Exposições, Gastronomia, Família,
  Feiras e Académico (podes escolher várias ao mesmo tempo)
• Mostrar só os eventos grátis
• Pesquisar por artista, sala ou bairro
• Guardar favoritos com um toque, sem criar conta
• Abrir a localização no mapa, adicionar ao calendário e partilhar com amigos
• Ir diretamente para a página oficial do evento ou para a bilheteira
• Usar a app em português ou em inglês

TODA A CIDADE, ATUALIZADA TODOS OS DIAS
A agenda é atualizada diariamente a partir das programações públicas das salas, da Câmara
Municipal, da Universidade, de clubes e de organizadores de todo o concelho de Coimbra,
incluindo as freguesias fora do centro.

SEM CONTA, SEM PUBLICIDADE
Não pedimos registo nem dados pessoais. Os teus favoritos ficam só no teu telemóvel.

FALTA ALGUM EVENTO?
Usa "Sugerir evento" na app ou escreve para info@myowncity.net. Organizadores que queiram
corrigir ou retirar informação também podem contactar-nos.

My Own City, feito em Coimbra, para Coimbra.

### English (en-GB) — adicionar em "Gerir traduções"

**Name:** My Own City – Coimbra Events

**Short description:**
Concerts, theatre, sports and everything happening in Coimbra, in one place.

**Full description:**

Who said nothing ever happens in Coimbra?

My Own City brings the whole city's events together in one place: concerts, theatre,
stand-up, exhibitions, cinema, sports, food and wine, fairs, family activities and more.
Instead of jumping between dozens of websites and social media pages, open the app and see
what's on today, this weekend or next month.

WHAT YOU CAN DO
• Browse events by day, weekend or month
• Filter by category: Music, Theatre, Cinema, Sports, Exhibitions, Food & Drink, Family,
  Fairs and Academic (pick several at once)
• Show free events only
• Search by artist, venue or neighbourhood
• Save favourites with one tap, no account needed
• Open the venue on the map, add events to your calendar and share them with friends
• Go straight to the official event page or ticket office
• Use the app in English or Portuguese (event details stay in their original language)

THE WHOLE CITY, UPDATED DAILY
Events are updated every day from the public programmes of venues, the City Council, the
University, sports clubs and organisers across the municipality of Coimbra.

NO ACCOUNT, NO ADS
We don't ask you to sign up or for any personal data. Your favourites stay on your phone.

MISSING AN EVENT?
Use "Suggest an event" in the app or write to info@myowncity.net.

Perfect for students, Erasmus, visitors and everyone who lives in Coimbra.

## 7. Capturas de ecrã

Regras da Google: JPEG ou PNG sem transparência, cada lado entre 320 e 3840 px e o lado
maior **no máximo o dobro** do menor. As capturas de telemóveis modernos (ex.: 1080×2400)
passam desse limite e são rejeitadas: têm de ser cortadas ou enquadradas para 1080×1920.

Sugestão de 4 capturas (já em inglês e português, se possível):
1. Agenda de hoje com várias categorias
2. Filtro de categorias ou "Grátis" ativo
3. Página de um evento (imagem, data, local, botões Mapa/Calendário/Partilhar)
4. Favoritos ou pesquisa

## 8. Teste interno (antes de publicar)

**Testar e lançar → Testes → Teste interno → Criar nova versão**
1. Na primeira vez, aceitar **Play App Signing** (chave gerada pela Google).
2. Carregar o `.aab` do passo 3. Nome da versão: `1.0.0`. Notas: "Primeira versão".
3. **Testadores**: criar lista com os emails (Gmail) de quem vai testar.
4. Guardar → Rever versão → **Iniciar implementação para teste interno**.
5. Copiar o **link de participação** e abri-lo no telemóvel de cada tester → instalar
   pela Play Store. Fica disponível em minutos.

O que testar: abre e carrega eventos; filtros e pesquisa; favoritos ficam depois de
fechar a app; Mapa, Calendário, Partilhar e "Ver na fonte" abrem; inglês; modo sem rede.

## 9. Produção

**Testar e lançar → Produção**
1. **Países/regiões**: Adicionar → **todos os países** (ou, no mínimo, Portugal + UE +
   Reino Unido + Brasil). A app tem inglês e é útil a turistas e Erasmus.
2. **Criar nova versão** → "Adicionar da biblioteca" → escolher o mesmo `.aab` do teste.
3. Rever → **Enviar para revisão** (em "Vista geral da publicação").
4. Revisão: normalmente de algumas horas a 3 dias; numa conta nova pode chegar a ~7 dias.
   Chega um email quando estiver aprovada.

## 10. Depois de publicada

- Testar o link `https://play.google.com/store/apps/details?id=net.myowncity.app`
- Pôr o botão "Disponível na Google Play" no site
- Pedir aos testers da beta uma avaliação nos primeiros dias

## Próximas versões

1. Subir a versão no `pyproject.toml` e em `versao` dos dois `config.json` (ex.: 1.0.1).
2. Merge para `main` → correr "Google Play (.aab)" (o versionCode sobe sozinho).
3. Play Console → Produção (ou teste interno primeiro) → Criar nova versão → carregar.
4. Para avisar quem tem versões antigas: `versao_minima` na configuração remota.

### Versão 1.1.0 (lembretes, spots com "novos", calendário com pontos)

- **Notificações:** a app usa a extensão oficial `flet-notifications` (só na app; está em
  `[tool.flet.android] dependencies`, o site não a usa). O ícone pequeno das
  notificações é `android/res/drawable-*/ic_stat_myowncity.png` (`res_dir`).
  Os lembretes são locais (agendados pelo telemóvel) e inexatos (podem chegar uns
  minutos depois): não é preciso a permissão de alarmes exatos.
- **Data safety:** não muda (nada sai do telemóvel). A política de privacidade já refere
  os lembretes.
- **Testar no teste interno antes de produção:**
  1. Guardar um evento de amanhã → aparece "Permitir notificações?" → Permitir.
  2. Sobre → "Lembretes dos favoritos" ligado.
  3. Para ver um lembrete sem esperar: guardar um evento que comece daqui a 3 h e
     poucos minutos (o lembrete "Hoje às …" chega por volta de 3 h antes, com alguns
     minutos de atraso possível).
  4. Tocar na notificação → abre o evento.
  5. Desligar o interruptor → os lembretes saem (Definições do Android → Apps → My Own
     City → Notificações mostra o canal "Lembretes dos favoritos").
- **Ficha da loja (opcional):** acrescentar "Lembretes dos eventos que guardas" à
  descrição e "Reminders for the events you save" à versão inglesa.

## Ecrã de arranque (Android)

Ao abrir, a app passa por três ecrãs, todos com fundo preto `#0A0A0A`:

1. **Ecrã do sistema (Android 12+):** o logótipo de `src/assets/splash_android.png`
   (o `icon.png` com o fundo transparente), num círculo de 192 dp. Como o fundo é
   transparente, o `flet build` encolhe o desenho até caber no círculo: o ponto amarelo
   aparece inteiro.
2. **Ecrã do Flet** enquanto o Python arranca: só o preto (`[tool.flet.boot_screen.flet]`
   no `pyproject.toml`).
3. **Ecrã de arranque da app** (`src/views/ecra_arranque.py`): o mesmo ícone, do mesmo
   tamanho (`CAIXA_APP`) e ao centro; o nome e a frase aparecem devagar por baixo.

Se o logótipo mudar: gerar de novo o `splash_android.png` e acertar `CAIXA_APP` =
192 ÷ alcance radial do desenho (o teste `test_tamanho_do_icone_na_app_igual_ao_do_ecra_do_android`
diz se está certo).
