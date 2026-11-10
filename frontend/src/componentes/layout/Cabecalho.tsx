import { useState } from "react";
import { Link, NavLink } from "react-router";

import { BotaoOuvirPagina } from "../acessibilidade/BotaoOuvirPagina";
import { Logo } from "./Logo";

const LINKS = [
  { para: "/", rotulo: "Início" },
  { para: "/catalogo", rotulo: "Catálogo" },
] as const;

function classeLink({ isActive }: { isActive: boolean }) {
  const base = "block rounded-md px-3 py-2 font-semibold transition-colors";
  return isActive
    ? `${base} bg-primaria-700 text-white`
    : `${base} text-primaria-50 hover:bg-primaria-700 hover:text-white`;
}

export function Cabecalho() {
  const [menuAberto, setMenuAberto] = useState(false);
  const fecharMenu = () => setMenuAberto(false);

  return (
    <header className="bg-primaria-600 text-white shadow-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link to="/" aria-label="Elicibelts — página inicial" onClick={fecharMenu}>
          <Logo />
        </Link>

        <button
          type="button"
          className="rounded-md p-2 md:hidden"
          aria-expanded={menuAberto}
          aria-controls="menu-principal"
          onClick={() => setMenuAberto((aberto) => !aberto)}
        >
          <span className="sr-only">{menuAberto ? "Fechar menu" : "Abrir menu"}</span>
          <svg aria-hidden="true" viewBox="0 0 24 24" className="h-6 w-6" fill="none">
            <path
              d={menuAberto ? "M6 6l12 12M18 6L6 18" : "M4 7h16M4 12h16M4 17h16"}
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </button>

        <nav
          id="menu-principal"
          aria-label="Menu principal"
          className={`${menuAberto ? "block" : "hidden"} w-full md:block md:w-auto`}
        >
          <ul className="flex flex-col gap-1 md:flex-row md:items-center md:gap-2">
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
              <Link
                to="/entrar"
                onClick={fecharMenu}
                className="block rounded-md bg-secundaria-400 px-4 py-2 font-semibold text-slate-900 hover:bg-secundaria-500"
              >
                Entrar
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
}
