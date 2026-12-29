begin;
create extension if not exists pgtap with schema extensions;
select plan(6);

insert into auth.users (id, email) values
  ('00000000-0000-0000-0000-00000000000a', 'ana@exemplo.com'),
  ('00000000-0000-0000-0000-00000000000b', 'bia@exemplo.com');
insert into public.projetos (usuario_id, nome, tela, formato, entradas) values
  ('00000000-0000-0000-0000-00000000000a', 'da Ana', 'rampa', 1, '{}'),
  ('00000000-0000-0000-0000-00000000000b', 'da Bia', 'rampa', 1, '{}');
insert into public.assinaturas (usuario_id, plano) values ('00000000-0000-0000-0000-00000000000a', 'pago');

set local role anon;
set local request.jwt.claims = '{"role":"anon"}';
select throws_ok($$select public.excluir_minha_conta()$$, '42501', null, 'sem login não exclui');

set local role authenticated;
set local request.jwt.claims = '{"sub":"00000000-0000-0000-0000-00000000000a","role":"authenticated"}';
select lives_ok($$select public.excluir_minha_conta()$$, 'Ana exclui a própria conta');
select throws_ok(
  $$insert into public.projetos (nome, tela, formato, entradas) values ('volta', 'rampa', 1, '{}')$$,
  '23503', null, 'o acesso que ainda não venceu não grava mais nada');

reset role;
select results_eq($$select email::text from auth.users where email like '%@exemplo.com' and id::text like '00000000-%'$$,
  array['bia@exemplo.com'], 'só a conta da Ana saiu');
select results_eq($$select nome from public.projetos where usuario_id::text like '00000000-%'$$,
  array['da Bia'], 'os projetos dela saíram junto');
select is_empty($$select * from public.assinaturas where usuario_id = '00000000-0000-0000-0000-00000000000a'$$,
  'e a assinatura também');
select * from finish();
rollback;
