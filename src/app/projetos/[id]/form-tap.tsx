"use client";

import { useActionState } from "react";
import { Botao, Campo } from "@/components/campo";
import type { EstadoFormulario } from "@/lib/projetos/esquemas";
import { guardarTap } from "../actions";

export type ValoresTap = Record<string, string | number | null>;

const SECCOES: { titulo: string; campos: [string, string, ("text" | "textarea" | "date" | "number")?][] }[] = [
  {
    titulo: "Identificação",
    campos: [
      ["nome", "Nome do projecto"],
      ["elaboradoPor", "Elaborado por"],
      ["organizacaoContexto", "Organização / contexto", "textarea"],
      ["patrocinador", "Patrocinador (sponsor)"],
      ["gerente", "Gerente do projecto"],
      ["stakeholders", "Stakeholders principais", "textarea"],
    ],
  },
  {
    titulo: "Justificação e escopo",
    campos: [
      ["problema", "Problema a resolver / necessidade de negócio", "textarea"],
      ["objetivo", "Objectivo do projecto", "textarea"],
      ["beneficio", "Benefício esperado", "textarea"],
      ["escopoIncluido", "Escopo incluído", "textarea"],
      ["exclusoes", "Exclusões de escopo", "textarea"],
      ["premissas", "Premissas principais", "textarea"],
      ["restricoes", "Restrições", "textarea"],
      ["criteriosSucesso", "Critérios de sucesso", "textarea"],
    ],
  },
  {
    titulo: "Prazos",
    campos: [
      ["inicioReferencia", "Início de referência", "date"],
      ["dataEntregaComprometida", "Data de entrega comprometida (opcional)", "date"],
      ["horizonteMeses", "Horizonte de referência (meses)", "number"],
    ],
  },
];

export function FormTap({
  projetoId,
  valores,
  podeEditar,
}: {
  projetoId: string;
  valores: ValoresTap;
  podeEditar: boolean;
}) {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(
    guardarTap.bind(null, projetoId),
    {},
  );
  return (
    <form action={acao} className="space-y-8">
      {SECCOES.map((s) => (
        <fieldset key={s.titulo} disabled={!podeEditar} className="space-y-4">
          <legend className="mb-2 text-base font-semibold">{s.titulo}</legend>
          {s.campos.map(([nome, rotulo, tipo]) => (
            <Campo
              key={nome}
              nome={nome}
              rotulo={rotulo}
              tipo={tipo}
              valor={estado.valores?.[nome] ?? valores[nome]}
              erros={estado.erros?.[nome]}
              obrigatorio={nome === "nome"}
            />
          ))}
        </fieldset>
      ))}
      <div className="flex items-center gap-4">
        {podeEditar ? (
          <Botao pendente={pendente}>Guardar TAP</Botao>
        ) : (
          <p className="text-sm text-zinc-500">Só o gerente, o PMO ou o administrador podem editar o TAP.</p>
        )}
        {estado.mensagem && (
          <p role="status" className={`text-sm ${estado.ok ? "text-green-700" : "text-red-600"}`}>
            {estado.mensagem}
          </p>
        )}
      </div>
    </form>
  );
}
