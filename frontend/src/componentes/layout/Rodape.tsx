import { Link } from "react-router";

import { StatusSistema } from "./StatusSistema";

export function Rodape() {
  const ano = new Date().getFullYear();
  return (
    <footer className="mt-12 bg-primaria-900 text-primaria-100">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-6 text-sm md:flex-row md:items-center md:justify-between">
        <p>© {ano} Elicibelts. Todos os direitos reservados.</p>
        <nav aria-label="Documentos legais">
          <ul className="flex flex-wrap gap-4">
            <li>
              <Link to="/trocas-e-devolucoes" className="underline hover:text-white">
                Trocas, devoluções e contato
              </Link>
            </li>
            <li>
              <Link to="/termos-de-uso" className="underline hover:text-white">
                Termos de Uso
              </Link>
            </li>
            <li>
              <Link to="/politica-de-privacidade" className="underline hover:text-white">
                Política de Privacidade
              </Link>
            </li>
          </ul>
        </nav>
        <StatusSistema />
      </div>
    </footer>
  );
}
