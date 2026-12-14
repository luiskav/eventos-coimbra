# Como acrescentar uma fonte de eventos

1. **Encontrar a página de agenda** do site (a que lista vários eventos, não a de um evento).
2. **Verificar:**
   ```bash
   python -m scripts.verificar_fonte https://site.pt/agenda/
   ```
   - Se o robots.txt não permitir, a fonte fica de fora.
   - Lê os termos de utilização do site. Na dúvida, pergunta ao Luis (ou pede autorização à sala).
   - Se o texto passar de 100 000 tokens, encontra um seletor CSS da zona da agenda
     (no browser: botão direito → Inspecionar) e volta a correr com ele:
     `python -m scripts.verificar_fonte https://site.pt/agenda/ "#agenda"`
   - Se o texto não tiver os eventos, a página carrega-os com JavaScript. Procura um feed
     (RSS, iCal) ou deixa a fonte para depois.
   - Se a lista tiver os eventos mas **sem as datas** (ex.: BOL), usa `seguir_links` com
     um pedaço do endereço das páginas dos eventos (`/Comprar/Bilhetes/` na BOL) e
     `max_links` (25 por omissão): o scraper abre cada página e manda tudo ao Claude.
     Exemplos: `bol-salao-brazil`, `bol-tagv`. Uma sala nova na BOL é só copiar o bloco
     e trocar `id`, `nome` e `url` (`<sala>.bol.pt`).
3. **Guardar uma cópia da página** em `tests/fixtures/<id>.html` (no browser: Guardar como).
4. **Acrescentar ao `scraper/fontes.yaml`** com `ativa: false`.
   Se a página precisar de uma regra só para ela (ex.: mistura cidades), escreve-a no
   campo opcional `nota`: vai para as instruções do Claude dessa fonte. Exemplo na fonte
   `shotgun-centro`.
5. **Ensaio** (gasta uma fração de cêntimo da chave de desenvolvimento):
   ```bash
   python -m scraper.run --fonte <id> --ensaio
   ```
   Compara 5 eventos com o site: título, data, hora, local, preço.
6. Se estiver tudo certo, muda para `ativa: true` e abre o Pull Request (modelo "Nova fonte").
7. Depois do merge, corre o workflow **Scraper** à mão (Actions → Scraper → Run workflow,
   com o id da fonte) e confirma os eventos no Supabase.

## Fontes que não são páginas de agenda

| Tipo | Como se acrescenta | Ver |
|---|---|---|
| Conta de Instagram (sala, bar, organizador, clube) | uma linha na Google Sheet "My Own City – Instagram a seguir" (sem mexer no código; só contas profissionais) | `docs/MANUAL.md` 4b |
| Google Sheet (eventos introduzidos à mão, sugestões do formulário) | `tipo: folha` no `fontes.yaml` | `docs/MANUAL.md` 1 e 4 |
| Sala na BOL | bloco `bol-...` com `seguir_links` | acima, passo 2 |
