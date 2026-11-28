-- Versão beta: links partilhados (myowncity.net/evento/123) continuam válidos depois de o
-- evento acontecer. A app passa a poder ler qualquer evento publicado, de qualquer data.
-- A agenda continua a pedir só os eventos atuais (o filtro de datas está no pedido da app).
-- Os eventos ocultos (estado = 'oculto') continuam invisíveis.
drop policy if exists "leitura publica de eventos futuros" on events;
drop policy if exists "leitura publica de eventos publicados" on events;
create policy "leitura publica de eventos publicados" on events
  for select to anon, authenticated
  using (estado = 'publicado');
