-- Projetos salvos e planos. O app só usa a chave pública: quem protege os dados são as regras daqui.
-- Os limites são cobrados no banco porque o código do app roda no navegador do usuário.

create schema privado;
revoke all on schema privado from public;

-- limite_projetos nulo = sem limite
create table public.planos (
  id text primary key,
  limite_projetos integer check (limite_projetos >= 0)
);
insert into public.planos (id, limite_projetos) values ('gratis', 5), ('pago', null);

-- quem não tem linha aqui está no plano grátis; o usuário só lê a própria linha
create table public.assinaturas (
  usuario_id uuid primary key references auth.users (id) on delete cascade,
  plano text not null references public.planos (id),
  atualizado_em timestamptz not null default now()
);

-- só as entradas do formulário; o app recalcula ao abrir
create table public.projetos (
  id uuid primary key default gen_random_uuid(),
  usuario_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  nome text not null check (char_length(btrim(nome)) between 1 and 80),
  tela text not null check (char_length(tela) between 1 and 30),
  formato integer not null check (formato > 0),
  entradas jsonb not null check (jsonb_typeof(entradas) = 'object' and octet_length(entradas::text) <= 100000),
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);
create index projetos_do_usuario on public.projetos (usuario_id, atualizado_em desc);

alter table public.planos enable row level security;
alter table public.assinaturas enable row level security;
alter table public.projetos enable row level security;

revoke all on public.planos, public.assinaturas, public.projetos from anon, authenticated;
grant select on public.planos, public.assinaturas to authenticated;
-- por coluna: o usuário não escolhe o dono nem as datas
grant select, delete on public.projetos to authenticated;
grant insert (nome, tela, formato, entradas) on public.projetos to authenticated;
grant update (nome, formato, entradas) on public.projetos to authenticated;

create policy "planos visíveis para quem entrou" on public.planos
  for select to authenticated using (true);
create policy "lê a própria assinatura" on public.assinaturas
  for select to authenticated using ((select auth.uid()) = usuario_id);
create policy "lê os próprios projetos" on public.projetos
  for select to authenticated using ((select auth.uid()) = usuario_id);
create policy "cria projetos para si" on public.projetos
  for insert to authenticated with check ((select auth.uid()) = usuario_id);
create policy "altera os próprios projetos" on public.projetos
  for update to authenticated
  using ((select auth.uid()) = usuario_id) with check ((select auth.uid()) = usuario_id);
create policy "exclui os próprios projetos" on public.projetos
  for delete to authenticated using ((select auth.uid()) = usuario_id);

create function privado.cobrar_limite_de_projetos() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  limite integer;
begin
  -- uma criação por vez para cada usuário: dois pedidos simultâneos não passam juntos do limite
  perform pg_advisory_xact_lock(hashtextextended('projetos:' || new.usuario_id::text, 0));
  select p.limite_projetos into limite from public.planos p
    where p.id = coalesce((select a.plano from public.assinaturas a where a.usuario_id = new.usuario_id), 'gratis');
  if limite is not null
     and (select count(*) from public.projetos where usuario_id = new.usuario_id) >= limite then
    raise exception 'limite_de_projetos';
  end if;
  return new;
end $$;

create function privado.marcar_atualizacao() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.atualizado_em := now();
  return new;
end $$;

revoke all on all functions in schema privado from public;

create trigger cobrar_limite before insert on public.projetos
  for each row execute function privado.cobrar_limite_de_projetos();
create trigger marcar_atualizacao before update on public.projetos
  for each row execute function privado.marcar_atualizacao();

-- plano de quem chama, com as permissões de quem chama
create function public.meu_plano() returns json
language sql stable security invoker set search_path = '' as $$
  select json_build_object('plano', p.id, 'limite', p.limite_projetos)
  from public.planos p
  where p.id = coalesce((select a.plano from public.assinaturas a where a.usuario_id = (select auth.uid())), 'gratis')
$$;
revoke all on function public.meu_plano() from public, anon;
grant execute on function public.meu_plano() to authenticated;
