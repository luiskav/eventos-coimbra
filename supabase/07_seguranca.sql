-- Aviso de segurança do Supabase: função com search_path variável (lint 0011).
-- Aplicado ao projeto a 29/11/2026. Fixa o search_path para a função não poder
-- ser enganada por objetos com o mesmo nome noutros schemas.
alter function public.tocar_atualizado_em() set search_path = public, pg_temp;
