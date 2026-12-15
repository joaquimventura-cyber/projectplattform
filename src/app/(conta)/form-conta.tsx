"use client";

import Link from "next/link";
import { useActionState } from "react";
import { Botao, Campo } from "@/components/campo";
import type { EstadoFormulario } from "@/lib/projetos/esquemas";
import { aceitarConvite, entrar, registar } from "./actions";

export function FormEntrar() {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(entrar, {});
  return (
    <form action={acao} className="space-y-5">
      <Campo nome="email" valor={estado.valores?.email} rotulo="E-mail" tipo="email" obrigatorio erros={estado.erros?.email} />
      <Campo nome="senha" rotulo="Palavra-passe" tipo="password" obrigatorio erros={estado.erros?.senha} />
      {estado.mensagem && <p role="alert" className="text-sm text-red-600">{estado.mensagem}</p>}
      <Botao pendente={pendente} textoPendente="A entrar…">Entrar</Botao>
      <p className="text-sm text-zinc-600">
        Ainda não tem conta? <Link href="/registar" className="text-blue-700 hover:underline">Criar organização</Link>
      </p>
    </form>
  );
}

export function FormRegistar() {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(registar, {});
  return (
    <form action={acao} className="space-y-5">
      <Campo nome="organizacao" valor={estado.valores?.organizacao} rotulo="Organização" obrigatorio erros={estado.erros?.organizacao} />
      <Campo nome="nome" valor={estado.valores?.nome} rotulo="O seu nome" obrigatorio erros={estado.erros?.nome} />
      <Campo nome="email" valor={estado.valores?.email} rotulo="E-mail" tipo="email" obrigatorio erros={estado.erros?.email} />
      <Campo nome="senha" rotulo="Palavra-passe" tipo="password" obrigatorio erros={estado.erros?.senha} ajuda="Pelo menos 10 caracteres." />
      {estado.mensagem && <p role="alert" className="text-sm text-red-600">{estado.mensagem}</p>}
      <Botao pendente={pendente} textoPendente="A criar…">Criar conta</Botao>
      <p className="text-sm text-zinc-600">
        Já tem conta? <Link href="/entrar" className="text-blue-700 hover:underline">Entrar</Link>
      </p>
    </form>
  );
}

export function FormAceitarConvite({ token, email }: { token: string; email: string }) {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(aceitarConvite, {});
  return (
    <form action={acao} className="space-y-5">
      <input type="hidden" name="token" value={token} />
      <p className="text-sm">
        E-mail: <strong>{email}</strong>
      </p>
      <Campo nome="nome" valor={estado.valores?.nome} rotulo="O seu nome" obrigatorio erros={estado.erros?.nome} />
      <Campo nome="senha" rotulo="Palavra-passe" tipo="password" obrigatorio erros={estado.erros?.senha} ajuda="Pelo menos 10 caracteres." />
      {estado.mensagem && <p role="alert" className="text-sm text-red-600">{estado.mensagem}</p>}
      <Botao pendente={pendente} textoPendente="A criar…">Aceitar convite</Botao>
    </form>
  );
}
