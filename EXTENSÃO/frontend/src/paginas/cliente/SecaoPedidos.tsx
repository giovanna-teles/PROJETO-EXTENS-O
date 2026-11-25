import { Link, useSearchParams } from "react-router";

import { EtiquetaStatus } from "../../componentes/pedidos/ComponentesPedido";
import { Alerta } from "../../componentes/ui/Alerta";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { NOMES_FORMA_PAGAMENTO, NOMES_STATUS_PAGAMENTO, pedidosApi } from "../../servicos/pedidos";
import { formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";

/** RF-CLI-13: histórico de pedidos do cliente. */
export function SecaoPedidos() {
  useTituloPagina("Meus pedidos");
  const [parametros, setParametros] = useSearchParams();
  const pagina = Number(parametros.get("pagina") ?? "1") || 1;
  const { dados, erro, carregando } = useCarregar(
    (signal) => pedidosApi.listar(pagina, signal),
    [pagina],
  );

  if (carregando) return <Carregando />;
  if (erro) return <Alerta tipo="erro">{erro}</Alerta>;
  if (!dados) return null;

  return (
    <section aria-labelledby="titulo-pedidos">
      <h2 id="titulo-pedidos" className="text-xl font-semibold tracking-tight text-slate-900">
        Meus pedidos
      </h2>
      {dados.itens.length === 0 ? (
        <p className="mt-4 rounded-xl bg-white p-6 text-slate-700 shadow-sm">
          Você ainda não fez nenhum pedido.{" "}
          <Link to="/catalogo" className="font-semibold text-primaria-700 underline">
            Ver o catálogo
          </Link>
        </p>
      ) : (
        <ul className="mt-4 space-y-3">
          {dados.itens.map((p) => (
            <li key={p.numero} className="rounded-xl bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <Link
                    to={`/minha-conta/pedidos/${p.numero}`}
                    className="text-lg font-bold text-primaria-700 underline"
                  >
                    Pedido {p.numero}
                  </Link>
                  <p className="text-sm text-slate-700">
                    {formatarDataHora(p.criado_em)} · {p.quantidade_itens} item(ns) ·{" "}
                    {NOMES_FORMA_PAGAMENTO[p.forma_pagamento] ?? p.forma_pagamento}
                    {p.status === "AGUARDANDO_PAGAMENTO" && p.pagamento_status && (
                      <> · {NOMES_STATUS_PAGAMENTO[p.pagamento_status]}</>
                    )}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <strong>{formatarMoeda(p.total_centavos)}</strong>
                  <EtiquetaStatus status={p.status} />
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      <Paginacao
        pagina={dados.pagina}
        totalPaginas={dados.total_paginas}
        total={dados.total}
        aoMudar={(n) => setParametros({ pagina: String(n) })}
      />
    </section>
  );
}
