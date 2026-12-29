-- supabase test db
begin;
create extension if not exists pgtap with schema extensions;
select plan(20);

insert into auth.users (id, email) values
  ('00000000-0000-0000-0000-00000000000a', 'ana@exemplo.com'),
  ('00000000-0000-0000-0000-00000000000b', 'bia@exemplo.com');

-- Ana
set local role authenticated;
set local request.jwt.claims = '{"sub":"00000000-0000-0000-0000-00000000000a","role":"authenticated"}';

select is(public.meu_plano()::text, '{"plano" : "gratis", "limite" : 5}', 'sem assinatura, o plano é o grátis');
select throws_ok(
  $$insert into public.projetos (nome, tela, formato, entradas) select 'P', 'rampa', 1, '{}' from generate_series(1, 6)$$,
  'P0001', 'limite_de_projetos', 'seis de uma vez não passam');
select lives_ok(
  $$insert into public.projetos (nome, tela, formato, entradas) select 'P' || i, 'rampa', 1, '{}' from generate_series(1, 5) i$$,
  'cinco projetos cabem no grátis');
select throws_ok(
  $$insert into public.projetos (nome, tela, formato, entradas) values ('P6', 'rampa', 1, '{}')$$,
  'P0001', 'limite_de_projetos', 'o sexto não');
select lives_ok($$update public.projetos set nome = 'Novo nome' where nome = 'P1'$$, 'no limite ainda dá para alterar');
select lives_ok($$delete from public.projetos where nome = 'P2'$$, 'e excluir');
select throws_ok(
  $$insert into public.projetos (nome, tela, formato, entradas, usuario_id)
    values ('X', 'rampa', 1, '{}', '00000000-0000-0000-0000-00000000000b')$$,
  '42501', null, 'não cria projeto para outra pessoa');
select throws_ok(
  $$update public.projetos set usuario_id = '00000000-0000-0000-0000-00000000000b'$$,
  '42501', null, 'não transfere projeto');
select throws_ok(
  $$insert into public.assinaturas (usuario_id, plano) values ('00000000-0000-0000-0000-00000000000a', 'pago')$$,
  '42501', null, 'não se dá o plano pago');
select throws_ok($$update public.planos set limite_projetos = 99$$, '42501', null, 'não muda o limite');
select throws_ok(
  $$insert into public.projetos (nome, tela, formato, entradas) values ('  ', 'rampa', 1, '{}')$$,
  '23514', null, 'nome em branco é recusado');
select throws_ok(
  $$insert into public.projetos (nome, tela, formato, entradas)
    values ('G', 'rampa', 1, jsonb_build_object('x', repeat('a', 100001)))$$,
  '23514', null, 'projeto grande demais é recusado');

-- Bia
set local request.jwt.claims = '{"sub":"00000000-0000-0000-0000-00000000000b","role":"authenticated"}';
select is_empty($$select * from public.projetos$$, 'Bia não lê os projetos da Ana');
select is_empty($$update public.projetos set nome = 'invadido' returning id$$, 'nem altera');
select is_empty($$delete from public.projetos returning id$$, 'nem exclui');

-- Ana no plano pago
reset role;
select is((select count(*)::int from public.projetos where usuario_id = '00000000-0000-0000-0000-00000000000a'), 4, 'os projetos da Ana continuam lá');
insert into public.assinaturas (usuario_id, plano) values ('00000000-0000-0000-0000-00000000000a', 'pago');
set local role authenticated;
select is_empty($$select * from public.assinaturas$$, 'Bia não lê a assinatura da Ana');
set local request.jwt.claims = '{"sub":"00000000-0000-0000-0000-00000000000a","role":"authenticated"}';
select lives_ok(
  $$insert into public.projetos (nome, tela, formato, entradas) select 'Q', 'laje', 1, '{}' from generate_series(1, 20)$$,
  'no pago não há limite');

-- sem login
set local role anon;
set local request.jwt.claims = '{"role":"anon"}';
select throws_ok($$select * from public.projetos$$, '42501', null, 'sem login não lê projetos');
select throws_ok($$select public.meu_plano()$$, '42501', null, 'sem login não há plano');

select * from finish();
rollback;
