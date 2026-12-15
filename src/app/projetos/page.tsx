import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { db } from "@/lib/db";
import { METODOLOGIAS } from "@/lib/projetos/esquemas";
import { utilizadorAtual } from "@/lib/auth/dal";
import { veTodosOsProjetos } from "@/lib/auth/permissoes";

export default function PaginaProjetos() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Projectos</h1>
        <Link href="/projetos/novo" className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">
          Novo projecto
        </Link>
      </div>
      <Suspense fallback={<p className="text-sm text-zinc-500">A carregar…</p>}>
        <ListaProjetos />
      </Suspense>
    </div>
  );
}

async function ListaProjetos() {
  await connection();
  const u = await utilizadorAtual();
  const projetos = await db.projeto.findMany({
    where: {
      organizacaoId: u.organizacaoId,
      estado: { not: "ARQUIVADO" },
      ...(veTodosOsProjetos(u.papelOrg) ? {} : { membros: { some: { utilizadorId: u.id } } }),
    },
    include: { termoAbertura: { select: { gerente: true, inicioReferencia: true } } },
    orderBy: { atualizadoEm: "desc" },
  });
  if (projetos.length === 0)
    return <p className="text-sm text-zinc-600">Ainda não há projectos. Comece por criar um e preencher o Termo de Abertura.</p>;
  return (
    <table className="w-full overflow-hidden rounded-lg border border-zinc-200 bg-white text-sm dark:border-zinc-800 dark:bg-zinc-900">
      <thead className="bg-zinc-100 text-left dark:bg-zinc-800">
        <tr>
          <th className="px-4 py-2 font-medium">Projecto</th>
          <th className="px-4 py-2 font-medium">Metodologia</th>
          <th className="px-4 py-2 font-medium">Gerente</th>
          <th className="px-4 py-2 font-medium">Moeda</th>
          <th className="px-4 py-2 font-medium">Estado</th>
        </tr>
      </thead>
      <tbody>
        {projetos.map((p) => (
          <tr key={p.id} className="border-t border-zinc-200 dark:border-zinc-800">
            <td className="px-4 py-2">
              <Link href={`/projetos/${p.id}`} className="font-medium text-blue-700 hover:underline dark:text-blue-400">{p.nome}</Link>
            </td>
            <td className="px-4 py-2">{METODOLOGIAS[p.metodologia]}</td>
            <td className="px-4 py-2">{p.termoAbertura?.gerente ?? "—"}</td>
            <td className="px-4 py-2">{p.moedaProjeto} → {p.moedaReporte}</td>
            <td className="px-4 py-2 capitalize">{p.estado.toLowerCase()}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
