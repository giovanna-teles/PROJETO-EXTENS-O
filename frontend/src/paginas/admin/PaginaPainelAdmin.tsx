import { Link } from "react-router";

import { useSessao } from "../../contexto/SessaoContexto";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminCatalogo } from "../../servicos/catalogo";
import { adminPedidos } from "../../servicos/pedidos";
import { adminEmails } from "../../servicos/emails";
import { adminPosVenda } from "../../servicos/posvenda";
import { IndicadoresPainel } from "./IndicadoresPainel";

const ATALHOS = [
  {
    para: "/admin/pedidos",
    titulo: "Pedidos",
    texto: "Conferir pagamentos, separar e cancelar pedidos.",
  },
  {
    para: "/admin/produtos",
    titulo: "Produtos",
    texto: "Cadastrar, editar preços, fotos e ficha técnica.",
  },
  {
    para: "/admin/estoque",
    titulo: "Estoque",
    texto: "Alertas de estoque mínimo e movimentações.",
  },
  {
    para: "/admin/clientes",
    titulo: "Clientes",
    texto: "Consultar, bloquear e desbloquear clientes.",
  },
  {
    para: "/admin/relatorios",
    titulo: "Relatórios",
    texto: "Vendas, estoque, margem e financeiro em Excel, CSV ou PDF.",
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
  const alertas = useCarregar(adminCatalogo.alertasEstoque, []);
  const quantidadeAlertas = alertas.dados?.length ?? 0;
  const emAnalise = useCarregar(
    (signal) => adminPedidos.listar({ pagamento_em_analise: true, pagina: 1 }, signal),
    [],
  );
  const aguardandoConferencia = emAnalise.dados?.total ?? 0;
  const posVenda = useCarregar((signal) => adminPosVenda.pendencias(signal), []);
  const devolucoesSolicitadas = posVenda.dados?.devolucoes_solicitadas ?? 0;
  const estornosPendentes = posVenda.dados?.estornos_pendentes ?? 0;
  const emails = useCarregar((signal) => adminEmails.situacao(signal), []);
  const emailsFalhos = emails.dados?.falhas ?? 0;

  return (
    <section aria-labelledby="titulo-painel">
      <h1 id="titulo-painel" className="text-3xl font-bold text-primaria-900">
        Painel administrativo
      </h1>
      <p className="mt-1 text-slate-700">Bem-vindo(a), {usuario?.nome}.</p>
      {aguardandoConferencia > 0 && (
        <p className="mt-4 rounded-lg border-l-4 border-secundaria-500 bg-secundaria-100 px-4 py-3 text-slate-900">
          <strong>{aguardandoConferencia} pagamento(s)</strong> com comprovante aguardando sua
          conferência.{" "}
          <Link to="/admin/pedidos?em_analise=1" className="font-semibold underline">
            Conferir pagamentos
          </Link>
        </p>
      )}
      {(devolucoesSolicitadas > 0 || estornosPendentes > 0) && (
        <p className="mt-4 rounded-lg border-l-4 border-secundaria-500 bg-secundaria-100 px-4 py-3 text-slate-900">
          {devolucoesSolicitadas > 0 && (
            <>
              <strong>{devolucoesSolicitadas} devolução(ões)</strong> aguardando análise.{" "}
            </>
          )}
          {estornosPendentes > 0 && (
            <>
              <strong>{estornosPendentes} estorno(s)</strong> a fazer.{" "}
            </>
          )}
          <Link to="/admin/pos-venda" className="font-semibold underline">
            Ver pós-venda
          </Link>
        </p>
      )}
      {emailsFalhos > 0 && (
        <p className="mt-4 rounded-lg border-l-4 border-perigo-700 bg-red-50 px-4 py-3 text-red-900">
          <strong>{emailsFalhos} e-mail(s)</strong> não puderam ser enviados.{" "}
          <Link to="/admin/emails?status=FALHOU" className="font-semibold underline">
            Ver e-mails
          </Link>
        </p>
      )}
      {quantidadeAlertas > 0 && (
        <p className="mt-4 rounded-lg border-l-4 border-perigo-700 bg-red-50 px-4 py-3 text-red-900">
          <strong>{quantidadeAlertas} produto(s)</strong> abaixo do estoque mínimo.{" "}
          <Link to="/admin/estoque" className="font-semibold underline">
            Ver estoque
          </Link>
        </p>
      )}
      <IndicadoresPainel />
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
