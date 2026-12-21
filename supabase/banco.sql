-- Rodar uma vez em SQL Editor, no painel do Supabase. Pode rodar de novo sem estragar nada.
-- Só o servidor escreve aqui, quando o pagamento é confirmado. Cada pessoa só consegue ler a própria assinatura.
create table if not exists public.assinaturas (
  usuario uuid primary key references auth.users (id) on delete cascade,
  plano text not null check (plano in ('mensal', 'anual')),
  ate timestamptz not null,                 -- vale até aqui, mesmo que a pessoa cancele antes
  renova boolean not null default true,     -- falso depois de cancelar
  mudou timestamptz not null default now()
);

alter table public.assinaturas enable row level security;
revoke all on public.assinaturas from public, anon, authenticated;
grant select on public.assinaturas to authenticated;
grant all on public.assinaturas to service_role;

drop policy if exists "ler a propria assinatura" on public.assinaturas;
create policy "ler a propria assinatura" on public.assinaturas
  for select to authenticated using ((select auth.uid()) = usuario);
