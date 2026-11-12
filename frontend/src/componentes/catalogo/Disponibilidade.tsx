const POUCAS_UNIDADES = 5;

/** RN-EST-01: o cliente vê se há estoque; "últimas unidades" quando restam poucas. */
export function Disponibilidade({ quantidade }: { quantidade: number }) {
  if (quantidade <= 0) {
    return <p className="text-sm font-medium text-perigo-700">Indisponível no momento</p>;
  }
  if (quantidade <= POUCAS_UNIDADES) {
    return (
      <p className="text-sm font-medium text-slate-900">
        <span
          aria-hidden="true"
          className="mr-1 inline-block h-2 w-2 rounded-full bg-secundaria-500"
        />
        Últimas {quantidade} unidade{quantidade > 1 ? "s" : ""}
      </p>
    );
  }
  return (
    <p className="text-sm font-medium text-sucesso-700">
      <span aria-hidden="true" className="mr-1 inline-block h-2 w-2 rounded-full bg-sucesso-500" />
      Em estoque
    </p>
  );
}
