import { useState } from "react";
import { Link } from "react-router";

import { GraficoBarras } from "../../componentes/graficos/GraficoBarras";
import { useCarregar } from "../../hooks/useCarregar";
import { NOMES_STATUS_PEDIDO } from "../../servicos/pedidos";
import type { StatusPedido } from "../../servicos/pedidos";
import { relatoriosApi } from "../../servicos/relatorios";
import type { Dashboard } from "../../servicos/relatorios";
import { formatarMoeda } from "../../utilitarios/formatacao";

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const MESES_LONGOS = [
  "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
  "outubro", "novembro", "dezembro",
]; // prettier-ignore

function Indicador({
  rotulo,
  valor,
  detalhe,
}: {
  rotulo: string;
  valor: string;
  detalhe?: string;
}) {
  return (
    <div className="relative overflow-hidden rounded-xl bg-white p-5 shadow-sm">
      <span aria-hidden="true" className="absolute inset-x-0 top-0 h-0.5 bg-primaria-600" />
      <dt className="text-xs font-semibold tracking-wider text-slate-600 uppercase">{rotulo}</dt>
      <dd className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
        {valor}
      </dd>
      {detalhe && <dd className="mt-1 text-sm text-slate-600">{detalhe}</dd>}
    </div>
  );
}

function pontos(dados: Dashboard, periodo: "meses" | "dias") {
  if (periodo === "meses") {
    return dados.faturamento_mensal.map((p) => {
      const [ano, mes] = p.periodo.split("-").map(Number);
      return {
        rotulo: MESES[(mes ?? 1) - 1] ?? p.periodo,
        rotuloLongo: `${MESES_LONGOS[(mes ?? 1) - 1]} de ${ano}`,
        valor: p.valor_centavos,
      };
    });
  }
  return dados.faturamento_diario.map((p) => {
    const [ano, mes, dia] = p.periodo.split("-");
    return {
      rotulo: `${dia}/${mes}`,
      rotuloLongo: `${dia}/${mes}/${ano}`,
      valor: p.valor_centavos,
    };
  });
}

/** RF-ADM-02: indicadores de vendas, pedidos e contas + gráfico de faturamento. */
export function IndicadoresPainel() {
  const { dados, erro } = useCarregar((signal) => relatoriosApi.dashboard(signal), []);
  const [periodo, setPeriodo] = useState<"meses" | "dias">("meses");
  if (erro) return <p className="mt-6 text-slate-700">Indicadores indisponíveis no momento.</p>;
  if (!dados) return null;
  const contasPagar =
    dados.contas_pagar_vencidas.valor_centavos + dados.contas_pagar_proximos_dias.valor_centavos;

  return (
    <section aria-labelledby="titulo-indicadores" className="mt-6 space-y-6">
      <h2 id="titulo-indicadores" className="sr-only">
        Indicadores
      </h2>
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Indicador
          rotulo="Vendas hoje"
          valor={formatarMoeda(dados.hoje.faturamento_centavos)}
          detalhe={`${dados.hoje.pedidos} pedido(s)`}
        />
        <Indicador
          rotulo="Vendas no mês"
          valor={formatarMoeda(dados.mes.faturamento_centavos)}
          detalhe={`${dados.mes.pedidos} pedido(s)`}
        />
        <Indicador
          rotulo="Ticket médio do mês"
          valor={formatarMoeda(dados.mes.ticket_medio_centavos)}
        />
        <Indicador
          rotulo={`Contas a pagar (vencidas + ${dados.dias_contas} dias)`}
          valor={formatarMoeda(contasPagar)}
          detalhe={
            dados.contas_pagar_vencidas.quantidade > 0
              ? `${dados.contas_pagar_vencidas.quantidade} vencida(s)`
              : "nenhuma vencida"
          }
        />
      </dl>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl bg-white p-5 shadow-sm lg:col-span-2">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-slate-900">Faturamento</h3>
            <fieldset className="flex gap-0.5 rounded-lg bg-slate-100 p-0.5">
              <legend className="sr-only">Período do gráfico</legend>
              {(
                [
                  ["meses", "12 meses"],
                  ["dias", "30 dias"],
                ] as const
              ).map(([valor, rotulo]) => (
                <label
                  key={valor}
                  className={`cursor-pointer rounded-md px-3 py-1 text-xs font-semibold transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-secundaria-400 ${
                    periodo === valor
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <input
                    type="radio"
                    name="periodo-grafico"
                    value={valor}
                    checked={periodo === valor}
                    onChange={() => setPeriodo(valor)}
                    className="sr-only"
                  />
                  {rotulo}
                </label>
              ))}
            </fieldset>
          </div>
          <GraficoBarras
            titulo={
              periodo === "meses"
                ? "Faturamento por mês (últimos 12 meses)"
                : "Faturamento por dia (últimos 30 dias)"
            }
            pontos={pontos(dados, periodo)}
          />
        </div>
        <div className="rounded-xl bg-white p-5 shadow-sm">
          <h3 className="mb-2 text-base font-semibold text-slate-900">Pedidos em andamento</h3>
          <ul className="divide-y divide-slate-200">
            {dados.pedidos_por_status.map((s) => (
              <li key={s.status} className="flex justify-between py-2">
                <Link
                  to={`/admin/pedidos?status=${s.status}`}
                  className="text-primaria-700 underline"
                >
                  {NOMES_STATUS_PEDIDO[s.status as StatusPedido] ?? s.status}
                </Link>
                <span className="font-semibold text-slate-900 tabular-nums">{s.quantidade}</span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-sm text-slate-700">
            <Link to="/admin/relatorios" className="font-semibold text-primaria-700 underline">
              Ver todos os relatórios
            </Link>
          </p>
        </div>
      </div>
    </section>
  );
}
