import { NavLink, Outlet } from "react-router";

const ITENS = [
  { para: "/admin", rotulo: "Painel", fim: true },
  { para: "/admin/pedidos", rotulo: "Pedidos", fim: false },
  { para: "/admin/pos-venda", rotulo: "Pós-venda", fim: false },
  { para: "/admin/financeiro", rotulo: "Financeiro", fim: false },
  { para: "/admin/relatorios", rotulo: "Relatórios", fim: false },
  { para: "/admin/produtos", rotulo: "Produtos", fim: false },
  { para: "/admin/estoque", rotulo: "Estoque", fim: false },
  { para: "/admin/categorias", rotulo: "Categorias", fim: false },
  { para: "/admin/marcas", rotulo: "Marcas", fim: false },
  { para: "/admin/cupons", rotulo: "Cupons", fim: false },
  { para: "/admin/clientes", rotulo: "Clientes", fim: false },
  { para: "/admin/emails", rotulo: "E-mails", fim: false },
  { para: "/admin/auditoria", rotulo: "Auditoria", fim: false },
  { para: "/admin/configuracoes", rotulo: "Configurações", fim: false },
  { para: "/admin/backup", rotulo: "Backup", fim: false },
] as const;

/** Estrutura da área administrativa: menu lateral (vira barra no celular) + conteúdo. */
export function LayoutAdmin() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 md:flex-row">
      <nav aria-label="Menu administrativo" className="md:w-56 md:shrink-0">
        <p className="mb-2 text-sm font-bold tracking-wide text-slate-600 uppercase">
          Administração
        </p>
        <ul className="flex gap-1 overflow-x-auto md:flex-col">
          {ITENS.map((item) => (
            <li key={item.para}>
              <NavLink
                to={item.para}
                end={item.fim}
                className={({ isActive }) =>
                  `block rounded-lg px-4 py-2 font-semibold whitespace-nowrap ${
                    isActive
                      ? "bg-primaria-600 text-white"
                      : "text-slate-800 hover:bg-primaria-50 hover:text-primaria-700"
                  }`
                }
              >
                {item.rotulo}
              </NavLink>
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
