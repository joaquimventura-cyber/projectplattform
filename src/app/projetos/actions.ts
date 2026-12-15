"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { db } from "@/lib/db";
import {
  type EstadoFormulario,
  esquemaNovoProjeto,
  esquemaTap,
  lerFormulario,
  paraData,
} from "@/lib/projetos/esquemas";
import { organizacaoAtual } from "@/lib/projetos/organizacao";

// TODO(autenticação): verificar sessão e papel no projecto em cada acção (próxima entrega).

export async function criarProjeto(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaNovoProjeto.safeParse(lerFormulario(formData));
  if (!r.success) return { erros: z.flattenError(r.error).fieldErrors };
  const org = await organizacaoAtual();
  const indicadores = await db.indicador.findMany();

  const projeto = await db.projeto.create({
    data: {
      organizacaoId: org.id,
      nome: r.data.nome,
      metodologia: r.data.metodologia,
      moedaProjeto: r.data.moedaProjeto,
      moedaReporte: r.data.moedaReporte,
      calendarioId: org.calendarioPadraoId,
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
  if (!r.success) return { erros: z.flattenError(r.error).fieldErrors };
  const org = await organizacaoAtual();
  const projeto = await db.projeto.findFirst({ where: { id: projetoId, organizacaoId: org.id } });
  if (!projeto) return { mensagem: "Projecto não encontrado." };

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
