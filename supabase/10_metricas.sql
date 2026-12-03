-- =====================================================================
-- My Own City — contadores anónimos por evento (backlog A1)
-- Uma linha = um evento, um dia (hora de Lisboa), um tipo de ação, e quantas vezes.
-- Não guarda nada sobre quem clicou (nem IP, nem identificador, nem conta).
--
-- A app (chave anon) só pode CHAMAR a função `contar`, que soma 1.
-- Não pode ler, mudar nem apagar a tabela: os números ficam só para o Luis
-- (Table Editor ou SQL, ex.: ver o fim deste ficheiro).
-- =====================================================================

create table if not exists metricas (
  evento_id  bigint not null references events(id) on delete cascade,
  dia        date   not null,
  tipo       text   not null check (tipo in ('abrir', 'fonte', 'bilhetes', 'mapa', 'calendario',
                                               'partilhar', 'favorito', 'destaque_visto')),
  total      integer not null default 0,
  primary key (evento_id, dia, tipo)
);

alter table metricas enable row level security;
revoke all on metricas from anon, authenticated;   -- sem políticas: a chave pública não vê nada

create or replace function contar(p_evento bigint, p_tipo text)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  -- tipos desconhecidos e eventos que não existem são ignorados em silêncio
  if p_tipo not in ('abrir', 'fonte', 'bilhetes', 'mapa', 'calendario',
                    'partilhar', 'favorito', 'destaque_visto') then
    return;
  end if;
  if not exists (select 1 from events where id = p_evento) then
    return;
  end if;
  insert into metricas (evento_id, dia, tipo, total)
  values (p_evento, (now() at time zone 'Europe/Lisbon')::date, p_tipo, 1)
  on conflict (evento_id, dia, tipo) do update set total = metricas.total + 1;
end;
$$;

revoke all on function contar(bigint, text) from public;
grant execute on function contar(bigint, text) to anon, authenticated;

-- ---------------------------------------------------------------------
-- Consultas úteis (correr no SQL Editor):
--
-- Eventos mais vistos nos últimos 30 dias:
--   select e.titulo, e.local, sum(m.total) filter (where m.tipo = 'abrir') as aberturas,
--          sum(m.total) filter (where m.tipo in ('fonte', 'bilhetes')) as cliques_fonte
--   from metricas m join events e on e.id = m.evento_id
--   where m.dia >= current_date - 30
--   group by e.titulo, e.local order by aberturas desc nulls last limit 20;
--
-- Relatório de uma sala num mês (ex.: Salão Brazil, dezembro de 2026):
--   select e.titulo, m.tipo, sum(m.total) as total
--   from metricas m join events e on e.id = m.evento_id
--   where e.local ilike '%salão brazil%' and m.dia between '2026-12-01' and '2026-12-31'
--   group by e.titulo, m.tipo order by e.titulo, m.tipo;
-- ---------------------------------------------------------------------
