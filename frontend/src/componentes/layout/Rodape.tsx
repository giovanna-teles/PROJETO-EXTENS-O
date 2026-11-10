import { StatusSistema } from "./StatusSistema";

export function Rodape() {
  const ano = new Date().getFullYear();
  return (
    <footer className="mt-12 bg-primaria-900 text-primaria-100">
      <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-6 text-sm md:flex-row md:items-center md:justify-between">
        <p>© {ano} Elicibelts. Todos os direitos reservados.</p>
        <StatusSistema />
      </div>
    </footer>
  );
}
