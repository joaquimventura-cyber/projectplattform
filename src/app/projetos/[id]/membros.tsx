import { ROTULO_PAPEL_PROJETO, type PapelProjeto } from "@/lib/auth/permissoes";
import { removerMembro } from "../actions";
import { FormAdicionarMembro } from "./form-membro";

type Membro = { id: string; papel: PapelProjeto; recebeAlertas: boolean; utilizador: { nome: string; email: string } };

export function Membros({
  projetoId,
  membros,
  pessoas,
  podeEditar,
}: {
  projetoId: string;
  membros: Membro[];
  pessoas: { id: string; nome: string }[];
  podeEditar: boolean;
}) {
  const gerentes = membros.filter((m) => m.papel === "GERENTE").length;
  return (
    <div className="space-y-4">
      <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 text-sm dark:divide-zinc-800 dark:border-zinc-800">
        {membros.map((m) => (
          <li key={m.id} className="flex items-center justify-between px-4 py-2">
            <span>
              <strong>{m.utilizador.nome}</strong> · {ROTULO_PAPEL_PROJETO[m.papel]}
              <span className="text-zinc-500"> · {m.utilizador.email}{m.recebeAlertas ? " · recebe alertas" : ""}</span>
            </span>
            {podeEditar && !(m.papel === "GERENTE" && gerentes <= 1) && (
              <form action={removerMembro.bind(null, projetoId, m.id)}>
                <button type="submit" className="text-red-700 hover:underline">Remover</button>
              </form>
            )}
          </li>
        ))}
      </ul>
      {podeEditar && <FormAdicionarMembro projetoId={projetoId} pessoas={pessoas} />}
    </div>
  );
}
