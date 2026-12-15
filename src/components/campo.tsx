type Props = {
  nome: string;
  rotulo: string;
  erros?: string[];
  tipo?: "text" | "date" | "number" | "textarea" | "email" | "password";
  valor?: string | number | null;
  ajuda?: string;
  obrigatorio?: boolean;
};

export function Campo({ nome, rotulo, erros, tipo = "text", valor, ajuda, obrigatorio }: Props) {
  const classe =
    "w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-blue-600 focus:outline-none focus:ring-1 focus:ring-blue-600 dark:border-zinc-700 dark:bg-zinc-900";
  const idErro = erros?.length ? `${nome}-erro` : undefined;
  return (
    <div className="space-y-1">
      <label htmlFor={nome} className="block text-sm font-medium">
        {rotulo}
        {obrigatorio && <span className="text-red-600"> *</span>}
      </label>
      {tipo === "textarea" ? (
        <textarea id={nome} name={nome} rows={3} defaultValue={valor ?? ""} className={classe} aria-describedby={idErro} />
      ) : (
        <input id={nome} name={nome} type={tipo} defaultValue={tipo === "password" ? undefined : (valor ?? "")}
          autoComplete={tipo === "password" ? "current-password" : tipo === "email" ? "email" : undefined} required={obrigatorio} className={classe} aria-describedby={idErro} />
      )}
      {ajuda && <p className="text-xs text-zinc-500">{ajuda}</p>}
      {erros?.map((e) => (
        <p key={e} id={idErro} className="text-xs text-red-600">
          {e}
        </p>
      ))}
    </div>
  );
}

export function Botao({
  children,
  pendente,
  textoPendente = "A guardar…",
}: {
  children: React.ReactNode;
  pendente?: boolean;
  textoPendente?: string;
}) {
  return (
    <button
      type="submit"
      disabled={pendente}
      className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
    >
      {pendente ? textoPendente : children}
    </button>
  );
}
