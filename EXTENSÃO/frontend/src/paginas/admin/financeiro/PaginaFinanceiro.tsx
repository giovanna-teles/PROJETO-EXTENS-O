import { Link, useSearchParams } from "react-router";

import { useTituloPagina } from "../../../hooks/useTituloPagina";
import { AbaCadastros } from "./AbaCadastros";
import { AbaContas } from "./AbaContas";
import { AbaDre, AbaFluxo } from "./AbaFluxoDre";

const ABAS = [
  { id: "contas", rotulo: "Contas a pagar e receber" },
  { id: "fluxo", rotulo: "Fluxo de caixa" },
  { id: "dre", rotulo: "DRE" },
  { id: "cadastros", rotulo: "Cadastros e configurações" },
] as const;

/** Etapa 8 — financeiro (RF-ADM-13..17). Abas como links: navegáveis por teclado e no histórico. */
export function PaginaFinanceiro() {
  const [parametros] = useSearchParams();
  const aba = ABAS.find((a) => a.id === parametros.get("aba"))?.id ?? "contas";
  useTituloPagina(`Financeiro — ${ABAS.find((a) => a.id === aba)?.rotulo}`);
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Financeiro
      </h1>
      <nav aria-label="Seções do financeiro">
        <ul className="flex flex-wrap gap-2">
          {ABAS.map((a) => (
            <li key={a.id}>
              <Link
                to={`/admin/financeiro?aba=${a.id}`}
                aria-current={a.id === aba ? "page" : undefined}
                className={`block rounded-lg px-4 py-2 font-semibold ${
                  a.id === aba
                    ? "bg-primaria-600 text-white"
                    : "border border-primaria-600 bg-white text-primaria-700 hover:bg-primaria-50"
                }`}
              >
                {a.rotulo}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {aba === "contas" && <AbaContas />}
      {aba === "fluxo" && <AbaFluxo />}
      {aba === "dre" && <AbaDre />}
      {aba === "cadastros" && <AbaCadastros />}
    </div>
  );
}
