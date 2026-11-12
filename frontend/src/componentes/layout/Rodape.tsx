import { Link } from "react-router";

import { Logo } from "./Logo";
import { StatusSistema } from "./StatusSistema";

const CLASSE_LINK =
  "text-slate-300 underline decoration-slate-500 underline-offset-4 transition-colors hover:text-white hover:decoration-white";

export function Rodape() {
  const ano = new Date().getFullYear();
  return (
    <footer className="mt-16 bg-primaria-950 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr]">
          <div className="max-w-sm">
            <Logo claro />
            <p className="mt-4 text-sm leading-relaxed text-slate-300">
              Correias industriais, agrícolas e automotivas com estoque real e envio para todo o
              Brasil.
            </p>
          </div>
          <nav aria-label="Documentos legais">
            <p className="text-xs font-semibold tracking-wider text-slate-400 uppercase">
              Institucional
            </p>
            <ul className="mt-4 space-y-2.5 text-sm">
              <li>
                <Link to="/trocas-e-devolucoes" className={CLASSE_LINK}>
                  Trocas, devoluções e contato
                </Link>
              </li>
              <li>
                <Link to="/termos-de-uso" className={CLASSE_LINK}>
                  Termos de Uso
                </Link>
              </li>
              <li>
                <Link to="/politica-de-privacidade" className={CLASSE_LINK}>
                  Política de Privacidade
                </Link>
              </li>
              <li>
                <Link to="/creditos-das-imagens" className={CLASSE_LINK}>
                  Créditos das imagens
                </Link>
              </li>
            </ul>
          </nav>
        </div>
        <div className="mt-10 flex flex-col gap-3 border-t border-white/10 pt-6 text-sm text-slate-400 md:flex-row md:items-center md:justify-between">
          <p>© {ano} Elicibelts. Todos os direitos reservados.</p>
          <StatusSistema />
        </div>
      </div>
    </footer>
  );
}
