import { Link } from "react-router";

import { useSessao } from "../../contexto/SessaoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";

const ATALHOS = [
  {
    para: "/admin/clientes",
    titulo: "Clientes",
    texto: "Consultar, bloquear e desbloquear clientes.",
  },
  {
    para: "/admin/auditoria",
    titulo: "Auditoria",
    texto: "Histórico de ações e acessos ao sistema.",
  },
] as const;

export function PaginaPainelAdmin() {
  useTituloPagina("Painel administrativo");
  const { usuario } = useSessao();
  return (
    <section aria-labelledby="titulo-painel">
      <h1 id="titulo-painel" className="text-3xl font-bold text-primaria-900">
        Painel administrativo
      </h1>
      <p className="mt-1 text-slate-700">Bem-vindo(a), {usuario?.nome}.</p>
      <p className="mt-4 rounded-lg bg-primaria-50 px-4 py-3 text-primaria-900">
        O dashboard com indicadores de vendas, estoque e financeiro chega na Etapa 9.
      </p>
      <ul className="mt-6 grid gap-4 sm:grid-cols-2">
        {ATALHOS.map((atalho) => (
          <li key={atalho.para}>
            <Link
              to={atalho.para}
              className="block h-full rounded-xl border-t-4 border-secundaria-400 bg-white p-6 shadow-sm hover:shadow-md"
            >
              <span className="block text-lg font-bold text-primaria-700">{atalho.titulo}</span>
              <span className="mt-1 block text-slate-700">{atalho.texto}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
