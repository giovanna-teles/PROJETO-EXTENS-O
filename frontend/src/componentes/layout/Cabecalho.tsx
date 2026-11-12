import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router";

import { useCarrinho } from "../../contexto/CarrinhoContexto";
import { useSessao } from "../../contexto/SessaoContexto";
import { BotaoOuvirPagina } from "../acessibilidade/BotaoOuvirPagina";
import { Logo } from "./Logo";

const LINKS = [
  { para: "/", rotulo: "Início" },
  { para: "/catalogo", rotulo: "Catálogo" },
] as const;

const CLASSE_DESTAQUE =
  "block rounded-lg bg-primaria-600 px-4 py-2 text-sm font-semibold text-white shadow-xs " +
  "transition-colors hover:bg-primaria-700";

function classeLink({ isActive }: { isActive: boolean }) {
  const base = "block rounded-lg px-3 py-2 text-sm font-medium transition-colors";
  return isActive
    ? `${base} bg-slate-100 text-slate-900`
    : `${base} text-slate-700 hover:bg-slate-100 hover:text-slate-900`;
}

export function Cabecalho() {
  const [menuAberto, setMenuAberto] = useState(false);
  const { usuario, sair } = useSessao();
  const { quantidadeItens } = useCarrinho();
  const navegar = useNavigate();
  const fecharMenu = () => setMenuAberto(false);

  const aoSair = async () => {
    fecharMenu();
    await sair(() => navegar("/", { replace: true }));
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link
          to="/"
          aria-label="Elicibelts — página inicial"
          onClick={fecharMenu}
          className="rounded-lg"
        >
          <Logo />
        </Link>

        <button
          type="button"
          className="rounded-lg p-2 text-slate-700 hover:bg-slate-100 md:hidden"
          aria-expanded={menuAberto}
          aria-controls="menu-principal"
          onClick={() => setMenuAberto((aberto) => !aberto)}
        >
          <span className="sr-only">{menuAberto ? "Fechar menu" : "Abrir menu"}</span>
          <svg aria-hidden="true" viewBox="0 0 24 24" className="h-6 w-6" fill="none">
            <path
              d={menuAberto ? "M6 6l12 12M18 6L6 18" : "M4 7h16M4 12h16M4 17h16"}
              stroke="currentColor"
              strokeWidth="1.75"
              strokeLinecap="round"
            />
          </svg>
        </button>

        <nav
          id="menu-principal"
          aria-label="Menu principal"
          className={`${menuAberto ? "block" : "hidden"} w-full md:block md:w-auto`}
        >
          <ul className="flex flex-col gap-1 border-t border-slate-100 pt-3 md:flex-row md:items-center md:gap-1 md:border-0 md:pt-0">
            {LINKS.map((link) => (
              <li key={link.para}>
                <NavLink to={link.para} end className={classeLink} onClick={fecharMenu}>
                  {link.rotulo}
                </NavLink>
              </li>
            ))}
            <li>
              <BotaoOuvirPagina />
            </li>
            <li>
              <NavLink to="/carrinho" className={classeLink} onClick={fecharMenu}>
                <span className="flex items-center gap-2">
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    className="h-[18px] w-[18px]"
                    fill="none"
                  >
                    <path
                      d="M3 4h2l2.4 11.2a1 1 0 001 .8h9.2a1 1 0 001-.8L20 8H6.2M9 20a1 1 0 100-2 1 1 0 000 2zm8 0a1 1 0 100-2 1 1 0 000 2z"
                      stroke="currentColor"
                      strokeWidth="1.75"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                  Carrinho
                  {quantidadeItens > 0 && (
                    <span className="min-w-5 rounded-full bg-secundaria-400 px-1.5 text-center text-xs leading-5 font-bold text-slate-900">
                      {quantidadeItens}
                      <span className="sr-only"> {quantidadeItens === 1 ? "item" : "itens"}</span>
                    </span>
                  )}
                </span>
              </NavLink>
            </li>
            <li aria-hidden="true" className="mx-2 hidden h-6 w-px bg-slate-200 md:block" />
            {usuario ? (
              <>
                <li>
                  <Link
                    to={usuario.perfil === "ADMIN" ? "/admin" : "/minha-conta"}
                    onClick={fecharMenu}
                    className={CLASSE_DESTAQUE}
                  >
                    {usuario.perfil === "ADMIN" ? "Painel admin" : "Minha conta"}
                  </Link>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={aoSair}
                    className="block w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-slate-900"
                  >
                    Sair
                  </button>
                </li>
              </>
            ) : (
              <li>
                <Link to="/entrar" onClick={fecharMenu} className={CLASSE_DESTAQUE}>
                  Entrar
                </Link>
              </li>
            )}
          </ul>
        </nav>
      </div>
    </header>
  );
}
