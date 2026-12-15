"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";
import { projetoComPermissao, SemPermissao } from "@/lib/auth/dal";
import { db } from "@/lib/db";
import { guardarCronograma } from "@/lib/cronograma/servico";
import readXlsxFile from "read-excel-file/node";
import { escolherFolha, type Folha, lerFolhaCronograma } from "@/lib/cronograma/excel";
import { type ErroLinha, esquemaColuna, esquemaGuardar, type LinhaCronograma } from "@/lib/cronograma/tipos";

export type ResultadoGuardar = { ok: boolean; mensagem?: string; erros: ErroLinha[]; avisos: ErroLinha[] };
export type ResultadoColuna = { ok: boolean; mensagem?: string; id?: string };

async function exigirEdicao(projetoId: string): Promise<string | null> {
  try {
    const acesso = await projetoComPermissao(projetoId, "editar_projeto");
    return acesso ? null : "Projecto não encontrado.";
  } catch (e) {
    if (e instanceof SemPermissao) return e.message;
    throw e;
  }
}

function caminhos(projetoId: string) {
  revalidatePath(`/projetos/${projetoId}/cronograma`);
  revalidatePath(`/projetos/${projetoId}`);
}

export async function guardar(projetoId: string, dados: unknown): Promise<ResultadoGuardar> {
  const negado = await exigirEdicao(projetoId);
  if (negado) return { ok: false, mensagem: negado, erros: [], avisos: [] };
  const r = esquemaGuardar.safeParse(dados);
  if (!r.success) return { ok: false, mensagem: "Dados do cronograma inválidos.", erros: [], avisos: [] };
  const res = await guardarCronograma(projetoId, r.data.linhas);
  if (res.ok) caminhos(projetoId);
  return {
    ...res,
    mensagem: res.ok ? "Cronograma guardado." : "Corrija os erros assinalados antes de guardar.",
  };
}

export async function criarColuna(
  projetoId: string,
  dados: { nome: string; tipo: string; opcoes?: string },
): Promise<ResultadoColuna> {
  const negado = await exigirEdicao(projetoId);
  if (negado) return { ok: false, mensagem: negado };
  const r = esquemaColuna.safeParse(dados);
  if (!r.success) return { ok: false, mensagem: z.flattenError(r.error).fieldErrors.nome?.[0] ?? "Coluna inválida." };
  if (r.data.tipo === "LISTA" && !r.data.opcoes.length)
    return { ok: false, mensagem: "Indique as opções da lista, separadas por ponto e vírgula." };
  const total = await db.colunaCronograma.count({ where: { projetoId } });
  if (total >= 30) return { ok: false, mensagem: "Limite de 30 colunas personalizadas." };
  const ultima = await db.colunaCronograma.aggregate({ where: { projetoId }, _max: { ordem: true } });
  const c = await db.colunaCronograma.create({
    data: { projetoId, nome: r.data.nome, tipo: r.data.tipo, opcoes: r.data.opcoes, ordem: (ultima._max.ordem ?? -1) + 1 },
  });
  caminhos(projetoId);
  return { ok: true, id: c.id };
}

export async function editarColuna(
  projetoId: string,
  colunaId: string,
  dados: { nome: string; tipo: string; opcoes?: string },
): Promise<ResultadoColuna> {
  const negado = await exigirEdicao(projetoId);
  if (negado) return { ok: false, mensagem: negado };
  const r = esquemaColuna.safeParse(dados);
  if (!r.success) return { ok: false, mensagem: z.flattenError(r.error).fieldErrors.nome?.[0] ?? "Coluna inválida." };
  if (r.data.tipo === "LISTA" && !r.data.opcoes.length)
    return { ok: false, mensagem: "Indique as opções da lista, separadas por ponto e vírgula." };
  const n = await db.colunaCronograma.updateMany({
    where: { id: colunaId, projetoId },
    data: { nome: r.data.nome, tipo: r.data.tipo, opcoes: r.data.opcoes },
  });
  if (!n.count) return { ok: false, mensagem: "Coluna não encontrada." };
  caminhos(projetoId);
  return { ok: true, id: colunaId };
}

export async function moverColuna(projetoId: string, colunaId: string, sentido: -1 | 1): Promise<ResultadoColuna> {
  const negado = await exigirEdicao(projetoId);
  if (negado) return { ok: false, mensagem: negado };
  const cols = await db.colunaCronograma.findMany({ where: { projetoId }, orderBy: { ordem: "asc" } });
  const i = cols.findIndex((c) => c.id === colunaId);
  const j = i + sentido;
  if (i < 0 || j < 0 || j >= cols.length) return { ok: true };
  [cols[i], cols[j]] = [cols[j], cols[i]];
  await db.$transaction(cols.map((c, ordem) => db.colunaCronograma.update({ where: { id: c.id }, data: { ordem } })));
  caminhos(projetoId);
  return { ok: true };
}

export async function apagarColuna(projetoId: string, colunaId: string): Promise<ResultadoColuna> {
  const negado = await exigirEdicao(projetoId);
  if (negado) return { ok: false, mensagem: negado };
  await db.$transaction([
    db.colunaCronograma.deleteMany({ where: { id: colunaId, projetoId } }),
    // Remove o valor da coluna em todas as tarefas do projecto.
    db.$executeRaw`UPDATE atividade SET extras = extras - ${colunaId} WHERE projeto_id = ${projetoId}::uuid AND extras ? ${colunaId}`,
  ]);
  caminhos(projetoId);
  return { ok: true };
}

export type ResultadoImportar =
  | { ok: true; mensagem: string; linhas: LinhaImportadaComColunas[]; avisos: string[] }
  | { ok: false; mensagem: string };
type LinhaImportadaComColunas = Omit<LinhaCronograma, "id">;

const TAMANHO_MAXIMO = 8 * 1024 * 1024;

/**
 * Lê um ficheiro Excel com a estrutura do template (folha "02 Cronograma") e devolve as
 * linhas para o ecrã rever antes de guardar. Cria as colunas personalizadas que faltem.
 */
export async function importarExcel(projetoId: string, formData: FormData): Promise<ResultadoImportar> {
  const negado = await exigirEdicao(projetoId);
  if (negado) return { ok: false, mensagem: negado };
  const ficheiro = formData.get("ficheiro");
  if (!(ficheiro instanceof File) || ficheiro.size === 0) return { ok: false, mensagem: "Escolha um ficheiro Excel (.xlsx)." };
  if (ficheiro.size > TAMANHO_MAXIMO) return { ok: false, mensagem: "O ficheiro tem mais de 8 MB." };
  if (!/\.(xlsx|xlsm)$/i.test(ficheiro.name)) return { ok: false, mensagem: "Use um ficheiro .xlsx ou .xlsm (o formato antigo .xls não é suportado)." };

  let folhas: Folha[];
  try {
    folhas = (await readXlsxFile(Buffer.from(await ficheiro.arrayBuffer()))) as Folha[];
  } catch {
    return { ok: false, mensagem: "Não foi possível ler o ficheiro. Confirme que é um Excel válido (.xlsx)." };
  }
  const folha = escolherFolha(folhas);
  if (!folha) return { ok: false, mensagem: "Não encontrei a folha do cronograma (com as colunas \"EDT\" e \"Nome da tarefa\")." };
  const r = lerFolhaCronograma(folha);
  if (!r.ok) return { ok: false, mensagem: r.erro };

  // Colunas personalizadas: reutiliza as que já existem com o mesmo nome, cria as restantes.
  const existentes = await db.colunaCronograma.findMany({ where: { projetoId }, orderBy: { ordem: "asc" } });
  const porNome = new Map(existentes.map((c) => [c.nome.toLowerCase(), c.id]));
  let ordem = (existentes.at(-1)?.ordem ?? -1) + 1;
  const novas = r.colunas.filter((c) => !porNome.has(c.nome.toLowerCase())).slice(0, Math.max(0, 30 - existentes.length));
  for (const c of novas) {
    const criada = await db.colunaCronograma.create({ data: { projetoId, nome: c.nome, tipo: c.tipo, ordem: ordem++ } });
    porNome.set(c.nome.toLowerCase(), criada.id);
  }
  if (novas.length) caminhos(projetoId);

  const linhas = r.linhas.map((l) => ({
    ...l,
    extras: Object.fromEntries(
      Object.entries(l.extras)
        .map(([nome, v]) => [porNome.get(nome.toLowerCase()), v.slice(0, 500)] as const)
        .filter((par): par is readonly [string, string] => !!par[0]),
    ),
  }));
  const partes = [`${linhas.length} tarefas lidas da folha "${r.folha}".`];
  if (novas.length) partes.push(`Colunas criadas: ${novas.map((c) => c.nome).join(", ")}.`);
  partes.push("Reveja e carregue em “Guardar e calcular” para substituir o cronograma actual.");
  return { ok: true, mensagem: partes.join(" "), linhas, avisos: r.avisos };
}
