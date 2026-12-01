-- =====================================================================
-- My Own City — destaques patrocinados
-- Uma linha = um evento na faixa "Em destaque" entre `inicio` e `fim`
-- (dias inclusive, hora de Lisboa). Sem linhas ativas, a faixa não aparece.
--
-- A app (chave anon) só vê as linhas ativas hoje e só as colunas públicas.
-- `cliente`, `valor` e `notas` ficam privados (só no Table Editor).
-- =====================================================================

create table if not exists destaques (
  id         bigint generated always as identity primary key,
  evento_id  bigint not null references events(id) on delete cascade,
  inicio     date   not null default ((now() at time zone 'Europe/Lisbon')::date),
  fim        date   not null,
  ordem      int    not null default 0,        -- menor = aparece primeiro
  cliente    text,                              -- privado: quem pagou
  valor      numeric(10, 2),                    -- privado: quanto pagou (euros)
  notas      text,                              -- privado
  criado_em  timestamptz not null default now(),
  constraint destaques_datas check (fim >= inicio)
);

create index if not exists destaques_periodo on destaques (inicio, fim);

alter table destaques enable row level security;

drop policy if exists "leitura publica de destaques ativos" on destaques;
create policy "leitura publica de destaques ativos" on destaques
  for select to anon, authenticated
  using ((now() at time zone 'Europe/Lisbon')::date between inicio and fim);

-- Só as colunas públicas; nada de escrita para a chave pública.
revoke all on destaques from anon, authenticated;
grant select (evento_id, inicio, fim, ordem) on destaques to anon, authenticated;
