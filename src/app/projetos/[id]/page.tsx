import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";
import { db } from "@/lib/db";
import { deData, METODOLOGIAS } from "@/lib/projetos/esquemas";
import { projetoComPermissao } from "@/lib/auth/dal";
import { pode } from "@/lib/auth/permissoes";
import { FormTap } from "./form-tap";
import { Membros } from "./membros";

export default function PaginaProjeto({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<p className="text-sm text-zinc-500">A carregar…</p>}>
      <Projeto params={params} />
    </Suspense>
  );
}

const RE_UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

async function Projeto({ params }: { params: Promise<{ id: string }> }) {
  await connection();
  const { id } = await params;
  if (!RE_UUID.test(id)) notFound();
  const acesso = await projetoComPermissao(id, "ver_projeto");
  if (!acesso) notFound();
  const projeto = await db.projeto.findUniqueOrThrow({
    where: { id },
    include: {
      termoAbertura: true,
      membros: {
        include: { utilizador: { select: { nome: true, email: true } } },
        orderBy: [{ papel: "asc" }, { criadoEm: "asc" }],
      },
    },
  });
  const podeEditar = pode("editar_projeto", acesso.utilizador.papelOrg, acesso.papeis);
  const t = projeto.termoAbertura;
  const pessoas = podeEditar
    ? await db.utilizador.findMany({
        where: { organizacaoId: acesso.utilizador.organizacaoId, ativo: true },
        select: { id: true, nome: true },
        orderBy: { nome: "asc" },
      })
    : [];

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <p className="text-sm text-zinc-500">
          {METODOLOGIAS[projeto.metodologia]} · {projeto.moedaProjeto} → {projeto.moedaReporte}
        </p>
        <h1 className="text-2xl font-semibold">{projeto.nome}</h1>
        <nav className="flex gap-4 pt-2 text-sm">
          <Link href={`/projetos/${projeto.id}/cronograma`} className="font-medium text-blue-700 hover:underline">
            02 · Cronograma →
          </Link>
        </nav>
      </header>
      <section className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
        <h2 className="mb-6 text-lg font-semibold">01 · Termo de Abertura (TAP)</h2>
        <FormTap
          projetoId={projeto.id}
          podeEditar={podeEditar}
          valores={{
            nome: projeto.nome,
            elaboradoPor: t?.elaboradoPor ?? null,
            organizacaoContexto: t?.organizacaoContexto ?? null,
            problema: t?.problema ?? null,
            objetivo: t?.objetivo ?? null,
            beneficio: t?.beneficio ?? null,
            escopoIncluido: t?.escopoIncluido ?? null,
            exclusoes: t?.exclusoes ?? null,
            stakeholders: t?.stakeholders ?? null,
            patrocinador: t?.patrocinador ?? null,
            gerente: t?.gerente ?? null,
            premissas: t?.premissas ?? null,
            restricoes: t?.restricoes ?? null,
            criteriosSucesso: t?.criteriosSucesso ?? null,
            horizonteMeses: t?.horizonteMeses ?? null,
            inicioReferencia: deData(t?.inicioReferencia),
            dataEntregaComprometida: deData(t?.dataEntregaComprometida),
          }}
        />
      </section>
      <section className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
        <h2 className="mb-4 text-lg font-semibold">Membros do projecto</h2>
        <Membros projetoId={projeto.id} membros={projeto.membros} pessoas={pessoas} podeEditar={podeEditar} />
      </section>
    </div>
  );
}
