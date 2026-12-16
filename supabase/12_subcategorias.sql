-- 12. Subcategorias dos eventos (versão 1.1).
--
-- Códigos estáveis (ex.: "rock", "stand-up", "basquetebol"), definidos em
-- scraper/subcategorias.py e src/subcategorias.py. Preenchidos no fim de cada recolha
-- (scraper/classificar.py). Vazio = ainda não classificado (a app mostra-o em "Outros").
-- No futuro, servem de tópico às notificações das subcategorias favoritas.

alter table public.events add column if not exists subcategoria text;

-- filtros e contagens por categoria + subcategoria
create index if not exists events_categoria_subcategoria_idx
  on public.events (categoria, subcategoria);

-- a vista só de leitura dos estagiários passa a mostrar a coluna (no fim, como manda o
-- "create or replace view"); mantém security_invoker=false, como estava
create or replace view leitura.events with (security_invoker = false) as
  select id, chave, titulo, inicio, fim, local, categoria, preco, descricao, url, imagem,
         source_id, venue_id, estado, criado_em, atualizado_em, permanente, subcategoria
    from public.events;
