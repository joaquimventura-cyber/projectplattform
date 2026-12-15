import { FormNovoProjeto } from "./form-novo-projeto";

export default function PaginaNovoProjeto() {
  return (
    <div className="max-w-xl space-y-6">
      <h1 className="text-2xl font-semibold">Novo projecto</h1>
      <FormNovoProjeto />
    </div>
  );
}
