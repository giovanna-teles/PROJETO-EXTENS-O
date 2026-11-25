import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { Carregando } from "../componentes/ui/Carregando";
import { useSessao } from "../contexto/SessaoContexto";
import type { Perfil } from "../servicos/tipos";

/**
 * Exige login (e, opcionalmente, um perfil). Quem não está logado vai para /entrar e volta
 * para a página original depois do login.
 *
 * Importante: isto melhora a navegação, mas a SEGURANÇA de verdade está na API, que valida
 * a sessão e o perfil em cada requisição.
 */
export function RotaProtegida({ perfil, children }: { perfil?: Perfil; children: ReactNode }) {
  const { usuario, carregando } = useSessao();
  const local = useLocation();

  if (carregando) return <Carregando texto="Verificando acesso…" />;
  if (!usuario) {
    const voltar = encodeURIComponent(local.pathname + local.search);
    return <Navigate to={`/entrar?voltar=${voltar}`} replace />;
  }
  if (perfil && usuario.perfil !== perfil) {
    return <Navigate to={usuario.perfil === "ADMIN" ? "/admin" : "/minha-conta"} replace />;
  }
  return children;
}

/** Destino padrão após o login, conforme o perfil. */
export function destinoInicial(perfil: Perfil): string {
  return perfil === "ADMIN" ? "/admin" : "/minha-conta";
}

/** Só aceita caminhos internos (evita redirecionamento para sites externos). */
export function destinoSeguro(voltar: string | null, perfil: Perfil): string {
  if (voltar && voltar.startsWith("/") && !voltar.startsWith("//") && !voltar.includes("\\")) {
    const ehAdmin = voltar.startsWith("/admin");
    if (ehAdmin === (perfil === "ADMIN")) return voltar;
  }
  return destinoInicial(perfil);
}
