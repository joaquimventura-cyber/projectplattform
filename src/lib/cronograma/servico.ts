import "server-only";
import { Prisma } from "@/generated/prisma/client";
import { Calendario } from "@/lib/calc/calendario";
import { type AtividadeEntrada, calcularCronograma, compararEdt, normalizarEdt } from "@/lib/calc/cronograma";
import { escreverPredecessoras, lerPredecessoras } from "@/lib/calc/predecessoras";
import { db } from "@/lib/db";
import { type Calculado, type Coluna, type ErroLinha, type LinhaCronograma, lerNumero } from "./tipos";

const RE_DATA = /^\d{4}-\d{2}-\d{2}$/;
const iso = (d: Date | null) => (d ? d.toISOString().slice(0, 10) : "");
const paraDate = (s: string | null) => (s ? new Date(`${s}T00:00:00.000Z`) : null);

async function contexto(projetoId: string) {
  const projeto = await db.projeto.findUniqueOrThrow({
    where: { id: projetoId },
    include: { termoAbertura: true, calendario: { include: { feriados: true } } },
  });
  const calendario = new Calendario({
    diasUteis: projeto.calendario?.diasUteis,
    feriados: projeto.calendario?.feriados.map((f) => iso(f.data)),
  });
  const inicioProjeto = iso(projeto.termoAbertura?.inicioReferencia ?? null) || iso(new Date());
  return { calendario, inicioProjeto };
}

export async function carregarCronograma(projetoId: string) {
  const [atividades, colunas] = await Promise.all([
    db.atividade.findMany({
      where: { projetoId },
      include: { predecessoras: { include: { predecessora: { select: { idExibicao: true } } } } },
    }),
    db.colunaCronograma.findMany({ where: { projetoId }, orderBy: { ordem: "asc" } }),
  ]);
  atividades.sort((a, b) => compararEdt(a.edt, b.edt));
  const linhas: (LinhaCronograma & { calc: Calculado })[] = atividades.map((a) => ({
    id: a.id,
    idExibicao: a.idExibicao,
    edt: a.edt,
    nome: a.nome,
    duracaoDias: a.duracaoDias?.toString() ?? "",
    inicioMinimo: iso(a.inicioMinimo),
    terminoInformado: iso(a.terminoInformado),
    predecessoras: escreverPredecessoras(
      a.predecessoras
        .map((d) => ({ predecessora: d.predecessora.idExibicao, tipo: d.tipo, defasagemDias: d.defasagemDias }))
        .sort((x, y) => x.predecessora - y.predecessora),
    ),
    recursos: a.recursos ?? "",
    custo: a.custoInformado?.toString() ?? "",
    marco: a.marco,
    pctConcluido: a.pctConcluido.toString(),
    extras: (a.extras ?? {}) as Record<string, string>,
    calc: {
      inicio: iso(a.calcInicio) || null,
      termino: iso(a.calcTermino) || null,
      duracao: a.calcDuracao,
      custo: Number(a.calcCusto ?? 0),
      tipo: a.calcTipo ?? "ATIVIDADE",
      folga: a.calcFolga,
      critica: a.calcFolga === 0 && a.calcTipo !== "RESUMO",
      nivel: a.edt.split(".").length,
    },
  }));
  const cols: Coluna[] = colunas.map((c) => ({ id: c.id, nome: c.nome, tipo: c.tipo, opcoes: c.opcoes }));
  return { linhas, colunas: cols };
}

/**
 * Valida as linhas, recalcula o cronograma e grava tudo numa transacção.
 * Erros de identificação (ID/EDT duplicado ou em falta, predecessora mal escrita)
 * impedem a gravação; os restantes ficam como avisos, como no Excel.
 */
export async function guardarCronograma(
  projetoId: string,
  linhas: LinhaCronograma[],
): Promise<{ ok: boolean; erros: ErroLinha[]; avisos: ErroLinha[] }> {
  const erros: ErroLinha[] = [];
  const colunas = await db.colunaCronograma.findMany({ where: { projetoId } });
  const tiposColuna = new Map(colunas.map((c) => [c.id, c]));

  const entrada: AtividadeEntrada[] = [];
  const porId = new Map<number, LinhaCronograma>();
  for (const l of linhas) {
    const e = (mensagem: string) => erros.push({ idExibicao: l.idExibicao, mensagem });
    if (!l.nome) e("Falta o nome da tarefa");
    if (porId.has(l.idExibicao)) e("ID da tarefa duplicado");
    porId.set(l.idExibicao, l);
    const duracao = lerNumero(l.duracaoDias);
    if (duracao === "invalido" || (duracao !== null && (duracao < 0 || !Number.isInteger(duracao))))
      e("Duração deve ser um número inteiro de dias úteis");
    const custo = lerNumero(l.custo);
    if (custo === "invalido" || (custo !== null && custo < 0)) e("Informe custo numérico >= 0");
    const pct = lerNumero(l.pctConcluido);
    if (pct === "invalido" || (pct !== null && (pct < 0 || pct > 100))) e("% concluída deve estar entre 0 e 100");
    for (const [campo, v] of [["Início mínimo", l.inicioMinimo], ["Término informado", l.terminoInformado]] as const)
      if (v && !RE_DATA.test(v)) e(`${campo}: data inválida`);
    for (const [colId, v] of Object.entries(l.extras)) {
      const c = tiposColuna.get(colId);
      if (!c || !v) continue;
      if (c.tipo === "NUMERO" && lerNumero(v) === "invalido") e(`${c.nome}: número inválido`);
      if (c.tipo === "DATA" && !RE_DATA.test(v)) e(`${c.nome}: data inválida`);
      if (c.tipo === "LISTA" && !c.opcoes.includes(v)) e(`${c.nome}: opção inválida`);
    }
    const preds = lerPredecessoras(l.predecessoras);
    if (!preds.ok) e(preds.erro);
    entrada.push({
      id: l.idExibicao,
      edt: l.edt,
      nome: l.nome,
      duracaoDias: typeof duracao === "number" ? duracao : null,
      inicioMinimo: l.inicioMinimo || null,
      terminoInformado: l.terminoInformado || null,
      marco: l.marco,
      pctConcluido: typeof pct === "number" ? pct : 0,
      custo: typeof custo === "number" ? custo : null,
      predecessoras: preds.ok ? preds.valor : [],
    });
  }

  const { calendario, inicioProjeto } = await contexto(projetoId);
  const resultado = calcularCronograma(entrada, { inicioProjeto, calendario });
  const bloqueantes = /duplicado|Falta código EDT|EDT inválido|sem pai/;
  for (const er of resultado.erros) {
    if (bloqueantes.test(er.mensagem)) erros.push({ idExibicao: er.id, mensagem: er.mensagem });
  }
  const avisos = resultado.erros
    .filter((er) => !bloqueantes.test(er.mensagem))
    .map((er) => ({ idExibicao: er.id, mensagem: er.mensagem }));
  if (erros.length) return { ok: false, erros, avisos };

  const calcPorId = new Map(resultado.atividades.map((a) => [a.id, a]));
  const existentes = await db.atividade.findMany({ where: { projetoId }, select: { id: true } });
  const idsValidos = new Set(existentes.map((a) => a.id));
  const manter = linhas.map((l) => l.id).filter((id): id is string => !!id && idsValidos.has(id));

  await db.$transaction(
    async (tx) => {
      await tx.atividade.deleteMany({ where: { projetoId, id: { notIn: manter } } });
      // Liberta ID e EDT das linhas mantidas para evitar colisões de unicidade durante a troca.
      if (manter.length) {
        await tx.$executeRaw`UPDATE atividade SET id_exibicao = -id_exibicao, edt = 'tmp-' || id::text, pai_id = NULL WHERE projeto_id = ${projetoId}::uuid`;
      }
      const uuidPorEdt = new Map<string, string>();
      for (const [ordem, l] of linhas.entries()) {
        const c = calcPorId.get(l.idExibicao)!;
        const ent = entrada[ordem];
        const dados = {
          idExibicao: l.idExibicao,
          edt: normalizarEdt(l.edt),
          nome: l.nome,
          ordem,
          duracaoDias: ent.duracaoDias ?? null,
          inicioMinimo: paraDate(ent.inicioMinimo ?? null),
          terminoInformado: paraDate(ent.terminoInformado ?? null),
          marco: l.marco,
          pctConcluido: new Prisma.Decimal(ent.pctConcluido ?? 0),
          custoInformado: c.tipo === "RESUMO" || ent.custo == null ? null : new Prisma.Decimal(ent.custo),
          recursos: l.recursos || null,
          extras: Object.fromEntries(Object.entries(l.extras).filter(([k, v]) => v && tiposColuna.has(k))),
          calcInicio: paraDate(c.inicio),
          calcTermino: paraDate(c.termino),
          calcDuracao: c.duracao,
          calcCusto: new Prisma.Decimal(c.custo),
          calcTipo: c.tipo,
          calcFolga: c.folga,
        };
        const a = l.id && idsValidos.has(l.id)
          ? await tx.atividade.update({ where: { id: l.id }, data: dados })
          : await tx.atividade.create({ data: { ...dados, projetoId } });
        uuidPorEdt.set(dados.edt, a.id);
      }
      for (const [edt, id] of uuidPorEdt) {
        const i = edt.lastIndexOf(".");
        if (i > 0) await tx.atividade.update({ where: { id }, data: { paiId: uuidPorEdt.get(edt.slice(0, i)) } });
      }
      await tx.dependencia.deleteMany({ where: { sucessora: { projetoId } } });
      const uuidPorExibicao = new Map(linhas.map((l) => [l.idExibicao, uuidPorEdt.get(normalizarEdt(l.edt))!]));
      const deps = entrada.flatMap((a) =>
        (a.predecessoras ?? [])
          .filter((p) => uuidPorExibicao.has(p.predecessora) && p.predecessora !== a.id)
          .map((p) => ({
            predecessoraId: uuidPorExibicao.get(p.predecessora)!,
            sucessoraId: uuidPorExibicao.get(a.id)!,
            tipo: p.tipo ?? "TI",
            defasagemDias: p.defasagemDias ?? 0,
          })),
      );
      if (deps.length) await tx.dependencia.createMany({ data: deps });
    },
    { timeout: 30_000 },
  );
  return { ok: true, erros: [], avisos };
}
