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
  "block rounded-md bg-secundaria-400 px-4 py-2 font-semibold text-slate-900 hover:bg-secundaria-500";

function classeLink({ isActive }: { isActive: boolean }) {
  const base = "block rounded-md px-3 py-2 font-semibold transition-colors";
  return isActive
    ? `${base} bg-primaria-700 text-white`
    : `${base} text-primaria-50 hover:bg-primaria-700 hover:text-white`;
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
              <NavLink to="/carrinho" className={classeLink} onClick={fecharMenu}>
                <span className="flex items-center gap-2">
                  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none">
                    <path
                      d="M3 4h2l2.4 11.2a1 1 0 001 .8h9.2a1 1 0 001-.8L20 8H6.2M9 20a1 1 0 100-2 1 1 0 000 2zm8 0a1 1 0 100-2 1 1 0 000 2z"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                  Carrinho
                  {quantidadeItens > 0 && (
                    <span className="rounded-full bg-secundaria-400 px-2 text-sm font-bold text-slate-900">
                      {quantidadeItens}
                      <span className="sr-only"> {quantidadeItens === 1 ? "item" : "itens"}</span>
                    </span>
                  )}
                </span>
              </NavLink>
            </li>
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
                    className="block w-full rounded-md px-3 py-2 text-left font-semibold text-primaria-50 hover:bg-primaria-700 hover:text-white"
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
