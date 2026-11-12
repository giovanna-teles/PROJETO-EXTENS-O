import { NavLink, Outlet } from "react-router";

type Item = { para: string; rotulo: string; fim?: boolean };

/** Menu agrupado por assunto — mesmo conjunto de links, mais fácil de escanear. */
const GRUPOS: readonly { titulo: string; itens: readonly Item[] }[] = [
  { titulo: "Visão geral", itens: [{ para: "/admin", rotulo: "Painel", fim: true }] },
  {
    titulo: "Vendas",
    itens: [
      { para: "/admin/pedidos", rotulo: "Pedidos" },
      { para: "/admin/pos-venda", rotulo: "Pós-venda" },
      { para: "/admin/cupons", rotulo: "Cupons" },
      { para: "/admin/clientes", rotulo: "Clientes" },
    ],
  },
  {
    titulo: "Gestão",
    itens: [
      { para: "/admin/financeiro", rotulo: "Financeiro" },
      { para: "/admin/relatorios", rotulo: "Relatórios" },
    ],
  },
  {
    titulo: "Catálogo",
    itens: [
      { para: "/admin/produtos", rotulo: "Produtos" },
      { para: "/admin/estoque", rotulo: "Estoque" },
      { para: "/admin/categorias", rotulo: "Categorias" },
      { para: "/admin/marcas", rotulo: "Marcas" },
    ],
  },
  {
    titulo: "Sistema",
    itens: [
      { para: "/admin/emails", rotulo: "E-mails" },
      { para: "/admin/auditoria", rotulo: "Auditoria" },
      { para: "/admin/configuracoes", rotulo: "Configurações" },
      { para: "/admin/backup", rotulo: "Backup" },
    ],
  },
];

function classeItem({ isActive }: { isActive: boolean }) {
  const base =
    "relative block rounded-lg px-3 py-2 text-sm whitespace-nowrap transition-colors md:pl-4";
  return isActive
    ? `${base} bg-primaria-50 font-semibold text-primaria-700 md:before:absolute md:before:inset-y-2 md:before:left-0 md:before:w-0.5 md:before:rounded-full md:before:bg-primaria-600`
    : `${base} font-medium text-slate-700 hover:bg-slate-100 hover:text-slate-900`;
}

/** Estrutura da área administrativa: menu lateral (vira barra no celular) + conteúdo. */
export function LayoutAdmin() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6 md:flex-row md:gap-8 md:py-8">
      <nav
        aria-label="Menu administrativo"
        className="md:sticky md:top-24 md:w-56 md:shrink-0 md:self-start"
      >
        <p className="mb-3 px-1 text-[11px] font-semibold tracking-[0.14em] text-slate-600 uppercase">
          Administração
        </p>
        <ul className="flex gap-1 overflow-x-auto pb-1 md:flex-col md:gap-5 md:overflow-visible md:rounded-xl md:border md:border-slate-200/80 md:bg-white md:p-3 md:shadow-xs">
          {GRUPOS.map((grupo) => (
            <li key={grupo.titulo} className="shrink-0">
              <p className="hidden px-3 pb-1.5 text-[11px] font-semibold tracking-wider text-slate-600 uppercase md:block">
                {grupo.titulo}
              </p>
              <ul className="flex gap-1 md:flex-col md:gap-0.5">
                {grupo.itens.map((item) => (
                  <li key={item.para}>
                    <NavLink to={item.para} end={item.fim ?? false} className={classeItem}>
                      {item.rotulo}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </nav>
      <div className="min-w-0 flex-1">
        <Outlet />
      </div>
    </div>
  );
}
