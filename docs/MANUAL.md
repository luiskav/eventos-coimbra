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
