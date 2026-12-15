"use server";

import { redirect } from "next/navigation";
import { z } from "zod";
import { esquemaEntrar, esquemaRegistar } from "@/lib/auth/esquemas";
import { gerarHash, verificarSenha } from "@/lib/auth/senha";
import { obterSessao } from "@/lib/auth/sessao";
import { db } from "@/lib/db";
import { comErro, type EstadoFormulario, lerFormulario } from "@/lib/projetos/esquemas";

// Hash fixo para gastar o mesmo tempo quando o e-mail não existe.
const HASH_FALSO = "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$" + "A".repeat(86) + "==";

export async function entrar(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaEntrar.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  const u = await db.utilizador.findUnique({ where: { email: r.data.email } });
  const ok = await verificarSenha(r.data.senha, u?.senhaHash ?? HASH_FALSO);
  if (!u || !ok || !u.ativo) return comErro(formData, { mensagem: "E-mail ou palavra-passe incorrectos." });
  const sessao = await obterSessao();
  sessao.utilizadorId = u.id;
  await sessao.save();
  redirect("/projetos");
}

export async function registar(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaRegistar.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  if (await db.utilizador.findUnique({ where: { email: r.data.email } }))
    return comErro(formData, { erros: { email: ["Já existe uma conta com este e-mail."] } });

  const senhaHash = await gerarHash(r.data.senha);
  const utilizador = await db.$transaction(async (tx) => {
    const org = await tx.organizacao.create({ data: { nome: r.data.organizacao } });
    const cal = await tx.calendario.create({ data: { organizacaoId: org.id, nome: "Segunda a sexta" } });
    await tx.organizacao.update({ where: { id: org.id }, data: { calendarioPadraoId: cal.id } });
    return tx.utilizador.create({
      data: { organizacaoId: org.id, nome: r.data.nome, email: r.data.email, senhaHash, papelOrg: "ADMIN" },
    });
  });
  const sessao = await obterSessao();
  sessao.utilizadorId = utilizador.id;
  await sessao.save();
  redirect("/projetos");
}

export async function sair() {
  const sessao = await obterSessao();
  sessao.destroy();
  redirect("/entrar");
}
