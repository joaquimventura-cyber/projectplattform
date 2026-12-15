import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { FormAceitarConvite } from "@/app/(conta)/form-conta";
import { estadoConvite, hashToken } from "@/lib/auth/convites";
import { ROTULO_PAPEL_ORG } from "@/lib/auth/permissoes";
import { db } from "@/lib/db";

export default function PaginaConvite({ params }: { params: Promise<{ token: string }> }) {
  return (
    <div className="mx-auto max-w-sm space-y-6">
      <Suspense fallback={<p className="text-sm text-zinc-500">A carregar…</p>}>
        <Convite params={params} />
      </Suspense>
    </div>
  );
}

async function Convite({ params }: { params: Promise<{ token: string }> }) {
  await connection();
  const { token } = await params;
  const convite = await db.convite.findUnique({
    where: { tokenHash: hashToken(token) },
    include: { organizacao: { select: { nome: true } } },
  });
  if (!convite || estadoConvite(convite, new Date()) !== "pendente") {
    return (
      <>
        <h1 className="text-2xl font-semibold">Convite inválido</h1>
        <p className="text-sm text-zinc-600">
          Este convite expirou, foi revogado ou já foi usado. Peça um novo ao administrador da organização.
        </p>
        <Link href="/entrar" className="text-sm text-blue-700 hover:underline">Ir para Entrar</Link>
      </>
    );
  }
  return (
    <>
      <h1 className="text-2xl font-semibold">Entrar em {convite.organizacao.nome}</h1>
      <p className="text-sm text-zinc-600">
        Foi convidado como <strong>{ROTULO_PAPEL_ORG[convite.papelOrg]}</strong>. Crie a sua conta para continuar.
      </p>
      <FormAceitarConvite token={token} email={convite.email} />
    </>
  );
}
