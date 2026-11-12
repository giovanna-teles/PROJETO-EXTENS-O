import { Route, Routes } from "react-router";

import { LayoutPrincipal } from "./componentes/layout/LayoutPrincipal";
import { LayoutAdmin } from "./paginas/admin/LayoutAdmin";
import { PaginaAuditoria } from "./paginas/admin/PaginaAuditoria";
import { PaginaBackup } from "./paginas/admin/PaginaBackup";
import { PaginaClienteDetalhe } from "./paginas/admin/PaginaClienteDetalhe";
import { PaginaCategorias, PaginaMarcas } from "./paginas/admin/PaginaCategorias";
import { PaginaClientes } from "./paginas/admin/PaginaClientes";
import { PaginaConfiguracoes } from "./paginas/admin/PaginaConfiguracoes";
import { PaginaCupons } from "./paginas/admin/PaginaCupons";
import { PaginaEmails } from "./paginas/admin/PaginaEmails";
import { PaginaFinanceiro } from "./paginas/admin/financeiro/PaginaFinanceiro";
import { PaginaEstoque } from "./paginas/admin/PaginaEstoque";
import { PaginaPedidoAdmin } from "./paginas/admin/PaginaPedidoAdmin";
import { PaginaPedidos } from "./paginas/admin/PaginaPedidos";
import { PaginaPosVenda } from "./paginas/admin/PaginaPosVenda";
import { PaginaProdutoEdicao } from "./paginas/admin/PaginaProdutoEdicao";
import { PaginaProdutos } from "./paginas/admin/PaginaProdutos";
import { PaginaRelatorios } from "./paginas/admin/PaginaRelatorios";
import { PaginaPainelAdmin } from "./paginas/admin/PaginaPainelAdmin";
import { PaginaCarrinho } from "./paginas/cliente/PaginaCarrinho";
import { PaginaCheckout } from "./paginas/cliente/PaginaCheckout";
import { PaginaMinhaConta } from "./paginas/cliente/PaginaMinhaConta";
import { PaginaPedidoCliente } from "./paginas/cliente/PaginaPedidoCliente";
import { SecaoDados } from "./paginas/cliente/SecaoDados";
import { SecaoEnderecos } from "./paginas/cliente/SecaoEnderecos";
import { SecaoPedidos } from "./paginas/cliente/SecaoPedidos";
import { SecaoPrivacidade } from "./paginas/cliente/SecaoPrivacidade";
import { SecaoSeguranca } from "./paginas/cliente/SecaoSeguranca";
import { PaginaCadastro } from "./paginas/publico/PaginaCadastro";
import { PaginaConfirmarEmail } from "./paginas/publico/PaginaConfirmarEmail";
import { PaginaCreditosImagens } from "./paginas/publico/PaginaCreditosImagens";
import { PaginaCatalogo } from "./paginas/publico/PaginaCatalogo";
import { PaginaEntrar } from "./paginas/publico/PaginaEntrar";
import { PaginaEsqueciSenha } from "./paginas/publico/PaginaEsqueciSenha";
import { PaginaInicial } from "./paginas/publico/PaginaInicial";
import { PaginaNaoEncontrada } from "./paginas/publico/PaginaNaoEncontrada";
import { PaginaRedefinirSenha } from "./paginas/publico/PaginaRedefinirSenha";
import {
  PaginaPrivacidade,
  PaginaTermos,
  PaginaTrocasDevolucoes,
} from "./paginas/publico/PaginasLegais";
import { PaginaProduto } from "./paginas/publico/PaginaProduto";
import { RotaProtegida } from "./rotas/RotaProtegida";

export function App() {
  return (
    <Routes>
      <Route element={<LayoutPrincipal />}>
        <Route index element={<PaginaInicial />} />
        <Route path="catalogo" element={<PaginaCatalogo />} />
        <Route path="produto/:slug" element={<PaginaProduto />} />
        <Route path="carrinho" element={<PaginaCarrinho />} />
        <Route
          path="checkout"
          element={
            <RotaProtegida perfil="CLIENTE">
              <PaginaCheckout />
            </RotaProtegida>
          }
        />

        <Route path="entrar" element={<PaginaEntrar />} />
        <Route path="cadastro" element={<PaginaCadastro />} />
        <Route path="confirmar-email" element={<PaginaConfirmarEmail />} />
        <Route path="esqueci-senha" element={<PaginaEsqueciSenha />} />
        <Route path="redefinir-senha" element={<PaginaRedefinirSenha />} />
        <Route path="termos-de-uso" element={<PaginaTermos />} />
        <Route path="politica-de-privacidade" element={<PaginaPrivacidade />} />
        <Route path="trocas-e-devolucoes" element={<PaginaTrocasDevolucoes />} />
        <Route path="creditos-das-imagens" element={<PaginaCreditosImagens />} />

        <Route
          path="minha-conta"
          element={
            <RotaProtegida perfil="CLIENTE">
              <PaginaMinhaConta />
            </RotaProtegida>
          }
        >
          <Route index element={<SecaoDados />} />
          <Route path="pedidos" element={<SecaoPedidos />} />
          <Route path="pedidos/:numero" element={<PaginaPedidoCliente />} />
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
          <Route path="produtos" element={<PaginaProdutos />} />
          <Route path="produtos/:id" element={<PaginaProdutoEdicao />} />
          <Route path="categorias" element={<PaginaCategorias />} />
          <Route path="marcas" element={<PaginaMarcas />} />
          <Route path="estoque" element={<PaginaEstoque />} />
          <Route path="pedidos" element={<PaginaPedidos />} />
          <Route path="pedidos/:id" element={<PaginaPedidoAdmin />} />
          <Route path="pos-venda" element={<PaginaPosVenda />} />
          <Route path="cupons" element={<PaginaCupons />} />
          <Route path="configuracoes" element={<PaginaConfiguracoes />} />
          <Route path="clientes" element={<PaginaClientes />} />
          <Route path="clientes/:id" element={<PaginaClienteDetalhe />} />
          <Route path="auditoria" element={<PaginaAuditoria />} />
          <Route path="emails" element={<PaginaEmails />} />
          <Route path="financeiro" element={<PaginaFinanceiro />} />
          <Route path="relatorios" element={<PaginaRelatorios />} />
          <Route path="backup" element={<PaginaBackup />} />
        </Route>

        <Route path="*" element={<PaginaNaoEncontrada />} />
      </Route>
    </Routes>
  );
}
