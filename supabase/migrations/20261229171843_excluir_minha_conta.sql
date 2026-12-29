-- O usuário exclui a própria conta. Projetos, assinatura, identidades e sessões saem em cascata.
-- `security definer` porque o app, com a chave pública, não alcança `auth.users`; só apaga quem chama.
create function public.excluir_minha_conta() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'sem_login' using errcode = '42501';
  end if;
  delete from auth.users where id = auth.uid();
end $$;
revoke all on function public.excluir_minha_conta() from public, anon;
grant execute on function public.excluir_minha_conta() to authenticated;
