-- Rodar uma vez em SQL Editor, depois do banco.sql. Pode rodar de novo sem estragar nada.
-- Liga cada assinatura do Mercado Pago a uma conta. Só o servidor lê e escreve aqui.
create table if not exists public.pedidos (
  id text primary key,                      -- id da assinatura no Mercado Pago
  usuario uuid not null references auth.users (id) on delete cascade,
  plano text not null check (plano in ('mensal', 'anual')),
  situacao text not null default 'pending', -- pending, authorized, paused, cancelled
  autorizado timestamptz,                   -- quando a pessoa confirmou o pagamento
  ate timestamptz,                          -- fim do que já foi pago
  criado timestamptz not null default now()
);
create index if not exists pedidos_usuario on public.pedidos (usuario, criado desc);

alter table public.pedidos enable row level security;
revoke all on public.pedidos from public, anon, authenticated;
grant all on public.pedidos to service_role;
