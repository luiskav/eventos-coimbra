-- 11. Despertador do scraper: o Supabase lança o workflow "Scraper" do GitHub às 04:17 UTC.
--
-- O agendamento do próprio GitHub (schedule) chega a atrasar mais de 15 horas. Aqui, o
-- pg_cron chama a API do GitHub (workflow_dispatch) à hora certa e o GitHub arranca o
-- workflow em segundos. Os schedules do GitHub ficam como rede de segurança: só recolhem
-- se ainda não houver nenhuma execução de hoje (ver o job "verificar" em scraper.yml).
--
-- O token NÃO está neste ficheiro. É um fine-grained token do GitHub com acesso só ao
-- repositório luiskav/eventos-coimbra e só à permissão "Actions: Read and write",
-- guardado no Vault do Supabase pelo Luis, no SQL Editor:
--
--   select vault.create_secret('<token>', 'github_token_scraper',
--                              'Lança o workflow Scraper (Actions: read and write)');
--
-- Para o trocar (quando expirar):
--   select vault.update_secret(id, '<token novo>') from vault.secrets
--    where name = 'github_token_scraper';

create extension if not exists pg_cron;
create extension if not exists pg_net with schema extensions;

-- fora do schema "public": não fica exposta na API do site
create schema if not exists privado;
revoke all on schema privado from public, anon, authenticated;

create or replace function privado.lancar_scraper()
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  token text;
begin
  select decrypted_secret into token
    from vault.decrypted_secrets where name = 'github_token_scraper';
  if token is null then
    raise exception 'Falta o segredo github_token_scraper no Vault';
  end if;
  return net.http_post(
    url := 'https://api.github.com/repos/luiskav/eventos-coimbra/actions/workflows/scraper.yml/dispatches',
    headers := jsonb_build_object(
      'Authorization', 'Bearer ' || token,
      'Accept', 'application/vnd.github+json',
      'X-GitHub-Api-Version', '2022-11-28',
      'User-Agent', 'myowncity-supabase-cron'),
    body := jsonb_build_object('ref', 'main')
  );
end;
$$;

revoke all on function privado.lancar_scraper() from public, anon, authenticated;

-- 04:17 UTC todos os dias (o pg_cron do Supabase trabalha em UTC)
select cron.schedule('lancar-scraper', '17 4 * * *', 'select privado.lancar_scraper()');

-- Ver se correu (a resposta do GitHub fica na tabela do pg_net durante umas horas;
-- 204 = workflow lançado):
--   select status_code, content, created from net._http_response order by id desc limit 5;
--   select * from cron.job_run_details order by start_time desc limit 5;
