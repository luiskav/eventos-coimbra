# Introdução manual de eventos

Há duas maneiras de juntar eventos à mão, além do scraper.

## 1. Google Sheet (recomendado para o dia a dia)

Folha: **Eventos Coimbra — introdução manual** (no Google Drive do Luis).

- Cada linha do separador `eventos` é um evento. O separador `Como preencher` explica as colunas.
- Obrigatório: **Nome**, **Data início** (dd/mm/aaaa) e **Local**. O resto é opcional.
- A folha tem de estar partilhada como **Qualquer pessoa com o link: Leitor**. O scraper
  lê-a pelo link de exportação em CSV, sem login.
- Os eventos entram na app na recolha diária (04:17 UTC). Para ser já:
  GitHub → Actions → Scraper → Run workflow → fonte `manual`.
- Não gasta Claude: a folha já está organizada, por isso a fonte `manual` tem
  `tipo: folha` no `scraper/fontes.yaml`.
- Editar uma linha (por exemplo, mudar o preço) atualiza o evento. Mudar o nome, a data ou o
  local cria um evento novo, porque a chave única muda. Nesse caso, oculta o antigo
  no Supabase (coluna `estado` = `oculto`).
- Apagar uma linha da folha não apaga o evento da app. Para o esconder, usa a coluna
  `estado` = `oculto` no Supabase.

## 2. Supabase Table Editor (rápido, aparece logo)

Uma vez só: correr `supabase/04_manual.sql` no SQL Editor.

Depois: **Table Editor → events → Insert → Insert row** e preencher `titulo`, `inicio`
(data e hora), `local`, `categoria` (um destes: musica, teatro, exposicao, desporto,
academico, familia, feira, outro) e `url`. A `chave` e a fonte preenchem-se sozinhas.
O evento aparece na app no momento seguinte em que alguém a abrir.

## 3. Folha da tarefa agendada "Eventos Coimbra"

A tarefa agendada do Claude "Eventos Coimbra diários (Sheet + Supabase)" pesquisa
eventos todos os dias às 06:30 e escreve-os na Google Sheet "Eventos Coimbra".
O scraper lê essa folha às 07:47 UTC (fonte `tarefa-claude` no `fontes.yaml`),
como lê a folha de introdução manual. Não é preciso copiar nada.

- **Categorias da folha:** Música, Teatro, Cinema, Exposição e Feira passam direto.
  Conferência e Workshop ficam como **Académico**.
- **Data fim:** se for "N/A" (ou ficar vazia numa exposição), o evento é
  **permanente**: fica na app com "fim: N/A" até ser ocultado no Supabase
  (`estado = oculto`).
- **Repetidos:** antes de gravar, o scraper compara cada evento com os que já
  existem, de todas as fontes. Se for provavelmente o mesmo (nome parecido, mesmo
  dia e hora próxima, ou períodos sobrepostos nas exposições), não cria outro:
  completa o que já existe com o que lhe faltar (preço, descrição, imagem, fim,
  categoria). O registo da execução no Actions lista cada repetido em
  `repetido — <novo> = #<id> <existente>`.

## 4. Sugestões do público (Google Form "Sugerir um evento")

Quem usa a app carrega em **Sobre → Sugerir um evento** e preenche um Google Form.
As respostas caem numa Google Sheet; **só entram na app as linhas em que escreves
`sim` na coluna Publicar**. Assim nada é publicado sem passares os olhos.

Perguntas do formulário (os nomes têm de ser exatamente estes):

| Pergunta | Tipo | Obrigatória |
|---|---|---|
| Nome do evento | Resposta curta | sim |
| Data de início | Data | sim |
| Hora de início | Hora | não |
| Data de fim | Data | não |
| Local | Resposta curta | sim |
| Categoria | Lista pendente: Música, Teatro, Exposições, Desporto, Académico, Família, Feiras, Cinema, Outros | sim |
| Preço | Resposta curta (ex.: Gratuito, 8 €) | não |
| Link do evento | Resposta curta | não |
| Descrição | Parágrafo | não |
| O teu email (opcional) | Resposta curta | não |

Na folha de respostas, acrescenta à direita uma coluna com o título **Publicar**.
A fonte `sugestoes` do `scraper/fontes.yaml` lê essa folha todas as manhãs.

**As sugestões aprovadas mandam.** Se uma sugestão com `sim` corresponder a um evento que
já existe (nome parecido, mesma sala, até 2 dias de diferença), não se cria outro: o
evento existente fica com a data, a hora, o preço e o link do formulário (e a descrição,
se a do formulário for mais completa). A partir daí as outras fontes só o podem
completar (campos vazios), nunca alterar. Por isso, para corrigir um evento que veio
errado de outra fonte, basta aprovar uma sugestão com os dados certos.

## 4b. Instagram das salas e organizadores (API oficial da Meta)

A lista de contas a seguir é a Google Sheet **"My Own City – Instagram a seguir"**
(pasta Events Coimbra no Drive), partilhada como "Qualquer pessoa com o link: Leitor".

| Conta | Nome | Local | Categoria | Ativa | Notas |
|---|---|---|---|---|---|
| salao_brazil | Salão Brazil | Salão Brazil | musica | sim | |

- **Conta**: o @ (com ou sem @, ou o link do perfil). Só contas profissionais
  (Empresa ou Criador); as pessoais aparecem no log como erro e são ignoradas.
- **Local**: sala habitual, para quando a publicação não diz onde é.
- **Categoria**: musica, teatro, exposicao, desporto, academico, familia, feira,
  cinema, gastronomia ou outro; vazia = outro.
- **Ativa**: "não" para pôr em pausa sem apagar a linha; vazia = ativa.
- **Notas**: regra extra para o Claude (ex.: "só concertos com nome"). Para clubes e
  secções desportivas (ex.: Académica): `só jogos em casa em Coimbra, com data e hora;
  ignora resultados, jogos fora, treinos e convocatórias`, com Categoria `desporto`.

Todos os dias (na recolha das 04:17 UTC), o scraper lê as publicações das últimas 3 semanas de cada conta ativa
(Business Discovery, a partir de @my.own.city.coimbra) e o Claude extrai os eventos
com data. Uma chamada ao Claude por conta com publicações recentes.

O token é o `META_TOKEN` (utilizador do sistema "myowncity-scraper" no portfólio
My Own City, sem validade) e está só nos GitHub Secrets. Se for revogado, gera-se um
novo no mesmo utilizador do sistema e substitui-se o secret.

## 4c. Lembretes, spots e calendário (versão 1.1)

- **Lembretes dos favoritos** (só na app): quando alguém guarda um evento, o telemóvel
  agenda os avisos: na véspera às 19:00 e 3 h antes; exposições e feiras no início e
  na véspera de terminarem. Se a hora do evento mudar, os avisos acertam-se da próxima
  vez que a app abrir. Liga/desliga no Sobre. Nada passa por servidores nossos.
- **"N novos" nos spots:** cada spot seguido mostra os eventos que apareceram desde a
  última visita ao separador Spots, e o ícone Spots ganha um ponto amarelo.
- **Calendário com pontos:** no botão "Datas", os dias com eventos guardados têm um
  ponto amarelo. Um toque escolhe um dia; dois toques, um intervalo.

## 4d. Subcategorias (versão 1.1)

Ao escolher uma só categoria, aparece por baixo a linha das subcategorias que têm
eventos no período (ex.: Música → Rock, Fado, Jazz/Blues…). A lista está em
`scraper/subcategorias.py` e `src/subcategorias.py` (iguais; muda as duas). Os códigos
(ex.: `rock`) nunca mudam: servirão de tópico às notificações das subcategorias
favoritas. No fim de cada recolha, `scraper/classificar.py` classifica os eventos sem
subcategoria: desporto pela modalidade do título; o resto com o Claude Haiku (lotes de
40; sem pistas = "Outros"). O stand-up que estava em "Outro" passa para Teatro.
Para classificar tudo de uma vez: Actions → Scraper → Run workflow com `subcategorias`.

## 5. Versão em inglês

A interface tem português e inglês; os eventos ficam sempre na língua original.
- O seletor **PT | EN** fica no canto superior direito da Agenda. A escolha fica guardada
  no dispositivo. Na primeira visita, a app usa a língua do telemóvel ou do browser
  (português se for português, inglês em qualquer outro caso).
- Os textos dos ecrãs estão em `src/i18n.py` (uma chave, duas línguas).
- Os textos da cidade estão no `config.json` (nos dois ficheiros iguais):
  `categorias_en`, `slogan_en`, `texto_sobre_en` e `frases_sobre_en`.
- As páginas legais em inglês são `docs/privacy.md` e `docs/terms.md`
  (publicadas como privacy.html e terms.html).

## 6. Mudar a app sem nova versão na Play Store (configuração remota)

O site publica `https://myowncity.net/config-remoto.json`, feito a partir do
`src/conf/config.json` (e do `temas/coimbra/config.json`, que tem de ser igual).
A app Android lê-o ao arrancar e guarda uma cópia. Basta mudar o config.json no
GitHub e fazer o merge: o site publica-se e as apps instaladas apanham a mudança
da próxima vez que abrirem.

O que se pode mudar assim:

| Campo | Para quê |
|---|---|
| `slogan`, `texto_sobre`, `frases_sobre` (e `_en`) | Textos do Sobre e frase do arranque |
| `marca`, `contacto`, `url_sugerir`, `url_site` | Marca, email, formulário, site |
| `categorias`, `categorias_en`, `cores_categorias` | Botões das categorias (a ordem do ficheiro é a ordem dos botões) |
| `periodo_inicial` | `hoje`, `fim_de_semana` ou `tudo` |
| `por_pagina` | Eventos antes do "Ver mais" (10 a 200) |
| `dias_agenda` | Até quantos dias a app vai buscar eventos (1 a 365) |
| `aviso` | Faixa no topo da agenda (ver exemplo) |
| `versao_minima`, `url_loja` | Abaixo desta versão, a app mostra "Há uma nova versão" com o link da loja |
| `funcionalidades` | Ligar/desligar `gratis`, `sugerir`, `partilha`, `destaques`, `metricas`, `app_android` e `faixa_app` (`true`/`false`) |

- `metricas`: contadores anónimos por evento (tabela `metricas` no Supabase, ver
  `supabase/10_metricas.sql`). Ligado por omissão; `false` desliga-os no site e nas apps.
- `app_android`: só pôr `true` **depois de a app estar aprovada em produção** na Play
  Store. Liga o link da loja na página `myowncity.net/app` (no Android redireciona logo
  para a Play Store). Com `false`, a página mostra "Em breve na Google Play".
- `faixa_app`: faixa "My Own City para Android · Instalar" no topo do **site**, só em
  telemóveis Android e só com `app_android` a `true`. Quem a fechar no ✕ não a volta a ver
  nesse browser durante 30 dias. Ligada por omissão; `false` esconde-a.

Exemplo de consulta (Supabase → SQL Editor), eventos mais vistos dos últimos 30 dias:

```sql
select e.titulo, m.tipo, sum(m.total) as total
from metricas m join events e on e.id = m.evento_id
where m.dia >= current_date - 30
group by e.titulo, m.tipo order by total desc limit 20;
```

Exemplo de aviso (para desligar: `"aviso": {}`):

```json
"aviso": {
  "texto": "Queima das Fitas: vê a programação completa",
  "texto_en": "Queima das Fitas: see the full programme",
  "link": "https://myowncity.net/agenda.html",
  "desde": "2027-05-01",
  "ate": "2027-05-10"
}
```

Regras: links só com `https://`; datas no formato `AAAA-MM-DD`. Um valor errado é
ignorado (a app fica com o que já tinha), por isso um engano não a deixa em branco.
O nome, as cores do tema, as letras e a versão **nunca** vêm deste ficheiro.

## 7. Estatísticas do site (Cloudflare Web Analytics)

1. No Cloudflare: **Analytics & Logs → Web Analytics → Add a site** → `myowncity.net`.
2. Escolhe a opção do **JS snippet** e copia só o **token** (32 letras e números, o valor
   de `"token"` dentro do código que aparece).
3. No `src/conf/config.json` **e** no `temas/coimbra/config.json`, preenche
   `"cloudflare_analytics": "o-teu-token"` e faz o merge.

O deploy põe o script em todas as páginas do site (app, agenda, eventos e páginas
legais). Não usa cookies, por isso não é preciso aviso de consentimento; a política de
privacidade já o menciona. Para desligar, deixa o campo vazio (`""`).
Os números da app Android vêm da Play Console, não daqui.

## 8. Pedido de correção ou remoção (de uma sala, organizador ou fonte)

Os termos prometem resposta **até 3 dias úteis**. Os pedidos chegam ao
`info@myowncity.net` (reencaminhado para o Gmail).

1. **Responde logo** a confirmar que recebeste e que tratas do pedido.
2. **Retirar um evento:** no Supabase Table Editor, tabela `eventos`, muda `estado` para
   `oculto`. Não apagues a linha: o scraper voltava a criá-la; com `oculto` nunca mais
   aparece.
3. **Retirar só a imagem:** apaga o valor da coluna `imagem` e escreve no campo `notas`
   (ou num ficheiro teu) que a imagem não deve voltar; depois "Publicar site".
4. **Deixar de usar a fonte:** em `scraper/fontes.yaml` muda `ativa: true` para
   `ativa: false` nessa fonte e faz o merge. Se a fonte também aparece nas tarefas
   agendadas do Claude, pede para a retirar das instruções. Esconde os eventos dela que
   já estão publicados (passo 2).
5. **Corrigir informação:** edita a linha no Supabase (ou na Google Sheet, se o evento
   veio de lá).
6. Responde a dizer o que foi feito.

O robô identifica-se como `MyOwnCityBot` e respeita o `robots.txt`: se um site o
bloquear, deixa de ser lido na execução seguinte, sem ser preciso mexer em nada.

## 9. Destaques patrocinados (faixa "Em destaque")

A faixa só aparece quando há linhas ativas hoje na tabela `destaques`. Sem linhas,
a app fica exatamente como antes. Funciona no site e na app, sem nova versão.

**Uma vez só:** no Supabase, **SQL Editor**, cola e corre `supabase/09_destaques.sql`.

**Pôr um evento em destaque** (Table Editor → `destaques` → Insert row):

| Coluna | O que pôr |
|---|---|
| `evento_id` | o número do evento (o `id` na tabela `events`, ou o fim do link `myowncity.net/evento/536`) |
| `inicio` | primeiro dia em destaque (vazio = hoje) |
| `fim` | último dia em destaque (inclusive) |
| `ordem` | 0, 1, 2… o mais baixo aparece primeiro |
| `cliente`, `valor`, `notas` | para ti; a app nunca os lê |

Regras da faixa:
- No máximo **3 eventos**; os outros ficam à espera da ordem.
- Só eventos publicados e que ainda não passaram. Um evento `oculto` nunca aparece.
- Respeita os filtros de **categoria** e **Grátis**, mas não o período: um destaque da
  próxima semana aparece também em "Hoje".
- Desaparece durante a pesquisa.
- Leva sempre a etiqueta **Patrocinado** (Sponsored em inglês). Não a retires: a
  publicidade tem de ser reconhecível, e os termos prometem isso.
- Os eventos em destaque continuam também no seu lugar normal da lista.

A app lê os destaques ao abrir e em "Atualizar eventos". Para os ver logo no site,
basta recarregar a página. Para desligar a faixa toda de uma vez, sem apagar linhas,
põe `"destaques": false` em `funcionalidades` (secção 6).
