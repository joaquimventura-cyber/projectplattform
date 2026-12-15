import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";
import { estadoConvite } from "@/lib/auth/convites";
import { utilizadorAtual } from "@/lib/auth/dal";
import { podeGerirOrganizacao, ROTULO_PAPEL_ORG } from "@/lib/auth/permissoes";
import { db } from "@/lib/db";
import { alternarAtivo, revogarConvite } from "./actions";
import { FormConvidar, FormPapelOrg } from "./forms";

export default function PaginaOrganizacao() {
  return (
    <Suspense fallback={<p className="text-sm text-zinc-500">A carregar…</p>}>
      <Organizacao />
    </Suspense>
  );
}

async function Organizacao() {
  await connection();
  const u = await utilizadorAtual();
  if (!podeGerirOrganizacao(u.papelOrg)) notFound();
  const [pessoas, convites] = await Promise.all([
    db.utilizador.findMany({ where: { organizacaoId: u.organizacaoId }, orderBy: { nome: "asc" } }),
    db.convite.findMany({
      where: { organizacaoId: u.organizacaoId, aceiteEm: null },
      orderBy: { criadoEm: "desc" },
      take: 50,
    }),
  ]);
  const agora = new Date();
  const pendentes = convites.filter((c) => estadoConvite(c, agora) === "pendente");

  return (
    <div className="space-y-10">
      <header>
        <p className="text-sm text-zinc-500">Organização</p>
        <h1 className="text-2xl font-semibold">{u.organizacaoNome}</h1>
      </header>

      <section className="space-y-4">
        <h2 className="text-lg font-semibold">Pessoas</h2>
        <table className="w-full rounded-lg border border-zinc-200 bg-white text-sm dark:border-zinc-800 dark:bg-zinc-900">
          <thead className="bg-zinc-100 text-left dark:bg-zinc-800">
            <tr>
              <th className="px-4 py-2 font-medium">Nome</th>
              <th className="px-4 py-2 font-medium">E-mail</th>
              <th className="px-4 py-2 font-medium">Papel</th>
              <th className="px-4 py-2 font-medium">Estado</th>
            </tr>
          </thead>
          <tbody>
            {pessoas.map((p) => (
              <tr key={p.id} className="border-t border-zinc-200 dark:border-zinc-800">
                <td className="px-4 py-2">{p.nome}{p.id === u.id && <span className="text-zinc-500"> (você)</span>}</td>
                <td className="px-4 py-2">{p.email}</td>
                <td className="px-4 py-2"><FormPapelOrg utilizadorId={p.id} papel={p.papelOrg} /></td>
                <td className="px-4 py-2">
                  {p.ativo ? "Activo" : "Desactivado"}
                  {p.id !== u.id && (
                    <form action={alternarAtivo.bind(null, p.id)} className="inline">
                      <button type="submit" className="ml-3 text-blue-700 hover:underline">
                        {p.ativo ? "Desactivar" : "Reactivar"}
                      </button>
                    </form>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="space-y-4">
        <h2 className="text-lg font-semibold">Convidar pessoa</h2>
        <FormConvidar />
        {pendentes.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-sm font-semibold">Convites pendentes</h3>
            <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 bg-white text-sm dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
              {pendentes.map((c) => (
                <li key={c.id} className="flex items-center justify-between px-4 py-2">
                  <span>
                    {c.email} · {ROTULO_PAPEL_ORG[c.papelOrg]} · expira em {c.expiraEm.toLocaleDateString("pt-PT")}
                  </span>
                  <form action={revogarConvite.bind(null, c.id)}>
                    <button type="submit" className="text-red-700 hover:underline">Revogar</button>
                  </form>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </div>
  );
}
