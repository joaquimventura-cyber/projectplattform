import { FormRegistar } from "../form-conta";

export default function PaginaRegistar() {
  return (
    <div className="mx-auto max-w-sm space-y-6">
      <h1 className="text-2xl font-semibold">Criar organização</h1>
      <p className="text-sm text-zinc-600">Fica como administrador da nova organização.</p>
      <FormRegistar />
    </div>
  );
}
