import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";
import { createHash } from "node:crypto";
import { projetoComPermissao } from "@/lib/auth/dal";
import { pode } from "@/lib/auth/permissoes";
import { carregarCronograma } from "@/lib/cronograma/servico";
import { Gantt } from "./gantt";
import { Grelha } from "./grelha";

const RE_UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default function PaginaCronograma({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<p className="text-sm text-zinc-500">A carregar…</p>}>
      <Cronograma params={params} />
    </Suspense>
  );
}

async function Cronograma({ params }: { params: Promise<{ id: string }> }) {
  await connection();
  const { id } = await params;
  if (!RE_UUID.test(id)) notFound();
  const acesso = await projetoComPermissao(id, "ver_projeto");
  if (!acesso) notFound();
  const podeEditar = pode("editar_projeto", acesso.utilizador.papelOrg, acesso.papeis);
  const { linhas, colunas } = await carregarCronograma(id);
  const versao = createHash("sha1").update(JSON.stringify(linhas)).digest("hex");

  return (
    <div className="relative left-1/2 w-[calc(100vw-3rem)] max-w-[110rem] -translate-x-1/2 space-y-6">
      <header className="space-y-1">
        <Link href={`/projetos/${id}`} className="text-sm text-blue-700 hover:underline">
          ← {acesso.projeto.nome}
        </Link>
        <h1 className="text-2xl font-semibold">02 · Cronograma</h1>
        <p className="text-sm text-zinc-500">
          Datas em dias úteis pelo calendário do projecto. Predecessoras como no Excel: 2;3II+1;4TT-2.
        </p>
      </header>
      <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
        <Grelha projetoId={id} linhas={linhas} colunas={colunas} versao={versao} podeEditar={podeEditar} />
      </section>
      <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
        <h2 className="mb-3 text-lg font-semibold">Gráfico de Gantt</h2>
        <Gantt linhas={linhas} />
      </section>
    </div>
  );
}
