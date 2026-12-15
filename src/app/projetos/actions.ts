"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { db } from "@/lib/db";
import {
  comErro,
  type EstadoFormulario,
  esquemaNovoProjeto,
  esquemaTap,
  lerFormulario,
  paraData,
} from "@/lib/projetos/esquemas";
import { projetoComPermissao, SemPermissao, utilizadorAtual } from "@/lib/auth/dal";

export async function criarProjeto(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaNovoProjeto.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  const u = await utilizadorAtual();
  const indicadores = await db.indicador.findMany();

  const projeto = await db.projeto.create({
    data: {
      organizacaoId: u.organizacaoId,
      nome: r.data.nome,
      metodologia: r.data.metodologia,
      moedaProjeto: r.data.moedaProjeto,
      moedaReporte: r.data.moedaReporte,
      calendarioId: u.calendarioPadraoId,
      membros: { create: { utilizadorId: u.id, papel: "GERENTE", recebeAlertas: true } },
      termoAbertura: { create: { inicioReferencia: paraData(r.data.inicioReferencia) } },
      metas: {
        create: indicadores.map((i) => ({
          indicadorCodigo: i.codigo,
          meta: i.metaPadrao,
          limiteCritico: i.limitePadrao,
          alertaEmail: i.alertaPadrao,
        })),
      },
    },
  });
  revalidatePath("/projetos");
  redirect(`/projetos/${projeto.id}`);
}

export async function guardarTap(
  projetoId: string,
  _: EstadoFormulario,
  formData: FormData,
): Promise<EstadoFormulario> {
  const r = esquemaTap.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  let acesso;
  try {
    acesso = await projetoComPermissao(projetoId, "editar_projeto");
  } catch (e) {
    if (e instanceof SemPermissao) return comErro(formData, { mensagem: e.message });
    throw e;
  }
  if (!acesso) return comErro(formData, { mensagem: "Projecto não encontrado." });

  const { nome, inicioReferencia, dataEntregaComprometida, ...texto } = r.data;
  const dados = {
    ...texto,
    inicioReferencia: paraData(inicioReferencia),
    dataEntregaComprometida: paraData(dataEntregaComprometida),
  };
  await db.$transaction([
    db.projeto.update({ where: { id: projetoId }, data: { nome } }),
    db.termoAbertura.upsert({
      where: { projetoId },
      update: dados,
      create: { projetoId, ...dados },
    }),
  ]);
  revalidatePath(`/projetos/${projetoId}`);
  revalidatePath("/projetos");
  return { ok: true, mensagem: "Termo de Abertura guardado." };
}
