import { sair } from "@/app/(conta)/actions";
import Link from "next/link";
import { utilizadorOpcional } from "@/lib/auth/dal";
import { podeGerirOrganizacao } from "@/lib/auth/permissoes";

export async function MenuUtilizador() {
  const u = await utilizadorOpcional();
  if (!u) return null;
  return (
    <div className="ml-auto flex items-center gap-4 text-zinc-600 dark:text-zinc-400">
      {podeGerirOrganizacao(u.papelOrg) && (
        <Link href="/organizacao" className="hover:text-zinc-900 dark:hover:text-zinc-100">Organização</Link>
      )}
      <span>
        {u.nome} · {u.organizacaoNome}
      </span>
      <form action={sair}>
        <button type="submit" className="hover:text-zinc-900 dark:hover:text-zinc-100">Sair</button>
      </form>
    </div>
  );
}
