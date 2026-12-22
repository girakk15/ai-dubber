-- Rodar uma vez em SQL Editor, no painel do Supabase. Pode rodar de novo sem estragar nada.
-- Estatísticas de uso mandadas pelo programa (programa/estatisticas.py). Nada aqui identifica a pessoa:
-- "aparelho" é um número sorteado no PC, sem ligação com a conta. O programa só consegue escrever; ler, só pelo painel.
create table if not exists public.estatisticas (
  id bigint generated always as identity primary key,
  quando timestamptz not null default now(),
  aparelho uuid not null,
  evento text not null check (evento in ('abriu', 'dublou', 'erro', 'limite')),
  versao text not null check (length(versao) <= 20),
  origem text check (origem in ('instalador', 'loja')),
  plano text check (plano in ('gratis', 'teste', 'assinante')),
  windows int check (windows between 0 and 100000),     -- número da compilação: 22000 ou mais é Windows 11
  minutos int check (minutos between 0 and 1440),       -- duração do vídeo dublado
  idioma text check (length(idioma) <= 10),
  qualidade text check (length(qualidade) <= 20),
  tradutor text check (length(tradutor) <= 20),
  pessoas int check (pessoas between 0 and 50),         -- quantas pessoas falam no vídeo
  fase text check (length(fase) <= 20),                 -- onde deu erro
  etapa int check (etapa between 0 and 20),
  erro text check (length(erro) <= 60)                  -- só o tipo do erro, nunca a mensagem
);
create index if not exists estatisticas_quando on public.estatisticas (quando desc);

alter table public.estatisticas enable row level security;
revoke all on public.estatisticas from public, anon, authenticated;
-- o programa escolhe as colunas, menos id e quando, que o banco preenche
grant insert (aparelho, evento, versao, origem, plano, windows, minutos, idioma, qualidade, tradutor, pessoas, fase, etapa, erro)
  on public.estatisticas to anon, authenticated;
grant all on public.estatisticas to service_role;

drop policy if exists "o programa manda" on public.estatisticas;
create policy "o programa manda" on public.estatisticas for insert to anon, authenticated with check (true);


-- ---------------------------------------------------------------- consultas prontas (copie uma por vez no SQL Editor)
-- Pessoas que abriram o programa, por dia:
--   select quando::date as dia, count(distinct aparelho) as pessoas from estatisticas
--   where evento = 'abriu' group by 1 order by 1 desc limit 30;
--
-- Pessoas ativas nos últimos 7 e 30 dias:
--   select count(distinct aparelho) filter (where quando > now() - interval '7 days') as semana,
--          count(distinct aparelho) filter (where quando > now() - interval '30 days') as mes from estatisticas;
--
-- Dublagens terminadas, por dia e por plano:
--   select quando::date as dia, plano, count(*) from estatisticas where evento = 'dublou' group by 1, 2 order by 1 desc;
--
-- Erros mais comuns na última semana:
--   select fase, etapa, erro, versao, count(*) from estatisticas
--   where evento = 'erro' and quando > now() - interval '7 days' group by 1, 2, 3, 4 order by 5 desc;
--
-- Quem bateu no limite do plano grátis:
--   select quando::date as dia, count(distinct aparelho) from estatisticas where evento = 'limite' group by 1 order by 1 desc;
--
-- Versões em uso hoje:
--   select versao, count(distinct aparelho) from estatisticas where quando > now() - interval '1 day' group by 1 order by 2 desc;
--
-- A política de privacidade promete guardar por até dois anos. Rodar de vez em quando:
--   delete from estatisticas where quando < now() - interval '2 years';
