import { Route, Routes } from "react-router";

import { LayoutPrincipal } from "./componentes/layout/LayoutPrincipal";
import { LayoutAdmin } from "./paginas/admin/LayoutAdmin";
import { PaginaAuditoria } from "./paginas/admin/PaginaAuditoria";
import { PaginaClienteDetalhe } from "./paginas/admin/PaginaClienteDetalhe";
import { PaginaClientes } from "./paginas/admin/PaginaClientes";
import { PaginaPainelAdmin } from "./paginas/admin/PaginaPainelAdmin";
import { PaginaMinhaConta } from "./paginas/cliente/PaginaMinhaConta";
import { SecaoDados } from "./paginas/cliente/SecaoDados";
import { SecaoEnderecos } from "./paginas/cliente/SecaoEnderecos";
import { SecaoPrivacidade } from "./paginas/cliente/SecaoPrivacidade";
import { SecaoSeguranca } from "./paginas/cliente/SecaoSeguranca";
import { PaginaCadastro } from "./paginas/publico/PaginaCadastro";
import { PaginaConfirmarEmail } from "./paginas/publico/PaginaConfirmarEmail";
import { PaginaEmConstrucao } from "./paginas/publico/PaginaEmConstrucao";
import { PaginaEntrar } from "./paginas/publico/PaginaEntrar";
import { PaginaEsqueciSenha } from "./paginas/publico/PaginaEsqueciSenha";
import { PaginaInicial } from "./paginas/publico/PaginaInicial";
import { PaginaNaoEncontrada } from "./paginas/publico/PaginaNaoEncontrada";
import { PaginaRedefinirSenha } from "./paginas/publico/PaginaRedefinirSenha";
import { PaginaPrivacidade, PaginaTermos } from "./paginas/publico/PaginasLegais";
import { RotaProtegida } from "./rotas/RotaProtegida";

export function App() {
  return (
    <Routes>
      <Route element={<LayoutPrincipal />}>
        <Route index element={<PaginaInicial />} />
        {/* Telas das próximas etapas — substituídas conforme forem implementadas. */}
        <Route path="catalogo" element={<PaginaEmConstrucao titulo="Catálogo" />} />

        <Route path="entrar" element={<PaginaEntrar />} />
        <Route path="cadastro" element={<PaginaCadastro />} />
        <Route path="confirmar-email" element={<PaginaConfirmarEmail />} />
        <Route path="esqueci-senha" element={<PaginaEsqueciSenha />} />
        <Route path="redefinir-senha" element={<PaginaRedefinirSenha />} />
        <Route path="termos-de-uso" element={<PaginaTermos />} />
        <Route path="politica-de-privacidade" element={<PaginaPrivacidade />} />

        <Route
          path="minha-conta"
          element={
            <RotaProtegida perfil="CLIENTE">
              <PaginaMinhaConta />
            </RotaProtegida>
          }
        >
          <Route index element={<SecaoDados />} />
          <Route path="enderecos" element={<SecaoEnderecos />} />
          <Route path="seguranca" element={<SecaoSeguranca />} />
          <Route path="privacidade" element={<SecaoPrivacidade />} />
        </Route>

        <Route
          path="admin"
          element={
            <RotaProtegida perfil="ADMIN">
              <LayoutAdmin />
            </RotaProtegida>
          }
        >
          <Route index element={<PaginaPainelAdmin />} />
          <Route path="clientes" element={<PaginaClientes />} />
          <Route path="clientes/:id" element={<PaginaClienteDetalhe />} />
          <Route path="auditoria" element={<PaginaAuditoria />} />
        </Route>

        <Route path="*" element={<PaginaNaoEncontrada />} />
      </Route>
    </Routes>
  );
}
