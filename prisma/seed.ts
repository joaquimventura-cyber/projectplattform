import "dotenv/config";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../src/generated/prisma/client";
import { INDICADORES, MOEDAS } from "./catalogo";

const db = new PrismaClient({ adapter: new PrismaPg({ connectionString: process.env.DATABASE_URL! }) });

async function main() {
  for (const i of INDICADORES) {
    const dados = {
      nome: i.nome, metodologias: i.metodologias, sentido: i.sentido,
      metaPadrao: i.meta, limitePadrao: i.limite, alertaPadrao: i.alerta, descricao: i.descricao,
    };
    await db.indicador.upsert({ where: { codigo: i.codigo }, update: dados, create: { codigo: i.codigo, ...dados } });
  }
  for (const m of MOEDAS) {
    await db.moeda.upsert({ where: { codigoIso: m.codigo }, update: { nome: m.nome }, create: { codigoIso: m.codigo, nome: m.nome } });
    const dataRef = new Date("2026-12-04T00:00:00Z");
    await db.taxaCambio.upsert({
      where: { moeda_dataRef: { moeda: m.codigo, dataRef } },
      update: { unidadesPorUsd: m.porUsd },
      create: { moeda: m.codigo, dataRef, unidadesPorUsd: m.porUsd, fonte: "Template Excel (indicativa)" },
    });
  }
  // Organização de demonstração até existir registo e login.
  const org = await db.organizacao.findFirst() ?? await db.organizacao.create({ data: { nome: "Organização demo" } });
  if (!(await db.calendario.findFirst({ where: { organizacaoId: org.id } }))) {
    const cal = await db.calendario.create({ data: { organizacaoId: org.id, nome: "Segunda a sexta" } });
    await db.organizacao.update({ where: { id: org.id }, data: { calendarioPadraoId: cal.id } });
  }
  console.log(`Seed concluído: ${INDICADORES.length} indicadores, ${MOEDAS.length} moedas, organização "${org.nome}".`);
}

main().finally(() => db.$disconnect());
