-- Nova categoria "gastronomia" (provas de vinho, jantares temáticos, festivais
-- gastronómicos, oficinas de culinária). Pode correr-se mais do que uma vez.
alter table events drop constraint if exists events_categoria_check;
alter table events add constraint events_categoria_check
  check (categoria in ('musica','teatro','exposicao','desporto','academico','familia',
                       'feira','cinema','gastronomia','outro'));
