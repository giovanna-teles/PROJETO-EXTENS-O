import { useState } from "react";
import type { FormEvent } from "react";

import { Campo } from "../../../componentes/formulario/Campo";
import { CampoSelecao } from "../../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../../componentes/ui/Alerta";
import { Botao } from "../../../componentes/ui/Botao";
import { Carregando } from "../../../componentes/ui/Carregando";
import { useCarregar } from "../../../hooks/useCarregar";
import { financeiroApi, hojeIso } from "../../../servicos/financeiro";
import type { Dre } from "../../../servicos/financeiro";
import { formatarData, formatarMoeda } from "../../../utilitarios/formatacao";

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

function nomePeriodo(periodo: string): string {
  if (periodo.length === 7) {
    const [ano, mes] = periodo.split("-");
    return `${MESES[Number(mes) - 1]}/${ano}`;
  }
  return formatarData(periodo);
}

/** RF-ADM-15: fluxo de caixa realizado (data do pagamento) e previsto (vencimento). */
export function AbaFluxo() {
  const [periodo, setPeriodo] = useState({
    inicio: hojeIso(-30),
    fim: hojeIso(60),
    agrupar: "dia" as "dia" | "mes",
  });
  const { dados, erro, carregando } = useCarregar(
    (signal) => financeiroApi.fluxo(periodo.inicio, periodo.fim, periodo.agrupar, signal),
    [periodo.inicio, periodo.fim, periodo.agrupar],
  );

  const aplicar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    setPeriodo({
      inicio: String(f.get("inicio")),
      fim: String(f.get("fim")),
      agrupar: f.get("agrupar") === "mes" ? "mes" : "dia",
    });
  };

  return (
    <div className="space-y-6">
      <form
        aria-label="Período do fluxo de caixa"
        onSubmit={aplicar}
        className="grid gap-4 rounded-xl bg-white p-4 shadow-sm md:grid-cols-4 md:items-end"
      >
        <Campo rotulo="De" name="inicio" type="date" defaultValue={periodo.inicio} required />
        <Campo rotulo="Até" name="fim" type="date" defaultValue={periodo.fim} required />
        <CampoSelecao
          rotulo="Agrupar por"
          name="agrupar"
          defaultValue={periodo.agrupar}
          opcoes={[
            { valor: "dia", texto: "Dia" },
            { valor: "mes", texto: "Mês" },
          ]}
        />
        <Botao type="submit">Atualizar</Botao>
      </form>
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados && !carregando && (
        <>
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Saldo no início", dados.saldo_inicial],
              ["Saldo previsto no fim", dados.saldo_final],
              ["A receber atrasado", dados.receber_atrasado_centavos],
              ["A pagar atrasado", dados.pagar_atrasado_centavos],
            ].map(([rotulo, valor]) => (
              <div key={rotulo} className="rounded-xl bg-white p-4 shadow-sm">
                <dt className="text-sm text-slate-700">{rotulo}</dt>
                <dd
                  className={`text-xl font-bold ${Number(valor) < 0 ? "text-perigo-700" : "text-primaria-900"}`}
                >
                  {formatarMoeda(Number(valor))}
                </dd>
              </div>
            ))}
          </dl>
          <p className="text-sm text-slate-700">
            Realizado: o que já entrou/saiu (data do pagamento). Previsto: contas em aberto pelo
            vencimento. Contas atrasadas aparecem à parte, acima.
          </p>
          {dados.periodos.length === 0 ? (
            <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
              Nenhuma movimentação no período.
            </p>
          ) : (
            <div
              className="overflow-x-auto rounded-xl bg-white shadow-sm"
              // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- área rolável: WCAG 2.1.1 (axe scrollable-region-focusable)
              tabIndex={0}
              role="region"
              aria-label="Tabela do fluxo de caixa (role para os lados se necessário)"
            >
              <table className="w-full text-right">
                <caption className="sr-only">Fluxo de caixa por período</caption>
                <thead className="bg-slate-100 text-sm text-slate-700">
                  <tr>
                    <th scope="col" className="px-4 py-3 text-left">
                      Período
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Entradas realizadas
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Saídas realizadas
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Entradas previstas
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Saídas previstas
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Saldo acumulado
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {dados.periodos.map((p) => (
                    <tr key={p.periodo} className="border-t border-slate-200">
                      <th scope="row" className="px-4 py-2 text-left font-normal">
                        {nomePeriodo(p.periodo)}
                      </th>
                      <td className="px-4 py-2">{formatarMoeda(p.entradas_realizadas)}</td>
                      <td className="px-4 py-2">{formatarMoeda(p.saidas_realizadas)}</td>
                      <td className="px-4 py-2">{formatarMoeda(p.entradas_previstas)}</td>
                      <td className="px-4 py-2">{formatarMoeda(p.saidas_previstas)}</td>
                      <td
                        className={`px-4 py-2 font-semibold ${p.saldo_acumulado < 0 ? "text-perigo-700" : ""}`}
                      >
                        {formatarMoeda(p.saldo_acumulado)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}

type LinhaDre = {
  rotulo: string;
  valor: (d: Dre) => number;
  sinal?: "−" | "+";
  total?: boolean;
};

const RECEITA_LIQUIDA: LinhaDre = {
  rotulo: "Receita líquida",
  valor: (d) => d.receita_liquida,
  total: true,
};
const LUCRO_BRUTO: LinhaDre = { rotulo: "Lucro bruto", valor: (d) => d.lucro_bruto, total: true };

const LINHAS: LinhaDre[] = [
  { rotulo: "Receita bruta", valor: (d) => d.receita_bruta },
  { rotulo: "Deduções (devoluções e impostos)", valor: (d) => d.deducoes, sinal: "−" },
  RECEITA_LIQUIDA,
  { rotulo: "CMV (custo das mercadorias vendidas)", valor: (d) => d.cmv, sinal: "−" },
  LUCRO_BRUTO,
  { rotulo: "Despesas operacionais", valor: (d) => d.despesas_operacionais, sinal: "−" },
  { rotulo: "Despesas financeiras", valor: (d) => d.despesas_financeiras, sinal: "−" },
  { rotulo: "Outras receitas", valor: (d) => d.outras_receitas, sinal: "+" },
  { rotulo: "Resultado do período", valor: (d) => d.resultado, total: true },
];

function margem(lucroBruto: number, receitaLiquida: number): string {
  if (!receitaLiquida) return "—";
  return `${((lucroBruto * 100) / receitaLiquida).toFixed(1).replace(".", ",")}%`;
}

/** RF-ADM-16: DRE gerencial mês a mês (regime de competência — RN-FIN-06). */
export function AbaDre() {
  const anoAtual = new Date().getFullYear();
  const [ano, setAno] = useState(anoAtual);
  const { dados, erro, carregando } = useCarregar(
    (signal) => financeiroApi.dreMensal(ano, signal),
    [ano],
  );
  const total = (linha: LinhaDre) => (dados ?? []).reduce((s, d) => s + linha.valor(d), 0);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-4 rounded-xl bg-white p-4 shadow-sm">
        <CampoSelecao
          rotulo="Ano"
          value={String(ano)}
          onChange={(e) => setAno(Number(e.target.value))}
          opcoes={[anoAtual - 2, anoAtual - 1, anoAtual, anoAtual + 1].map((a) => ({
            valor: String(a),
            texto: String(a),
          }))}
        />
        <p className="text-sm text-slate-700">
          Receitas e despesas pelo mês de competência. O CMV usa o custo de cada produto na data da
          venda. Compras de mercadoria não entram aqui (viram CMV quando vendidas).
        </p>
      </div>
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados && !carregando && (
        <>
          {dados[0]?.impostos_estimados && (
            <Alerta tipo="info">
              Impostos calculados pela alíquota estimada (Configurações do financeiro). As guias
              lançadas na categoria “Impostos sobre vendas” aparecem só no caixa.
            </Alerta>
          )}
          <div
            className="overflow-x-auto rounded-xl bg-white shadow-sm"
            // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- área rolável: WCAG 2.1.1 (axe scrollable-region-focusable)
            tabIndex={0}
            role="region"
            aria-label="Tabela da DRE (role para os lados para ver todos os meses)"
          >
            <table className="w-full text-right text-sm">
              <caption className="sr-only">DRE gerencial de {ano}, mês a mês</caption>
              <thead className="bg-slate-100 text-slate-700">
                <tr>
                  <th scope="col" className="px-3 py-2 text-left">
                    Linha
                  </th>
                  {MESES.map((m) => (
                    <th key={m} scope="col" className="px-3 py-2">
                      {m}
                    </th>
                  ))}
                  <th scope="col" className="px-3 py-2">
                    Total
                  </th>
                </tr>
              </thead>
              <tbody>
                {LINHAS.map((linha) => (
                  <tr
                    key={linha.rotulo}
                    className={`border-t border-slate-200 ${linha.total ? "bg-slate-50 font-bold" : ""}`}
                  >
                    <th scope="row" className="px-3 py-2 text-left whitespace-nowrap">
                      {linha.sinal && <span aria-hidden="true">({linha.sinal}) </span>}
                      {linha.rotulo}
                    </th>
                    {dados.map((d) => (
                      <td
                        key={d.inicio}
                        className={`px-3 py-2 whitespace-nowrap ${linha.valor(d) < 0 ? "text-perigo-700" : ""}`}
                      >
                        {formatarMoeda(linha.valor(d))}
                      </td>
                    ))}
                    <td className="px-3 py-2 whitespace-nowrap">{formatarMoeda(total(linha))}</td>
                  </tr>
                ))}
                <tr className="border-t border-slate-200">
                  <th scope="row" className="px-3 py-2 text-left">
                    Margem bruta
                  </th>
                  {dados.map((d) => (
                    <td key={d.inicio} className="px-3 py-2">
                      {margem(d.lucro_bruto, d.receita_liquida)}
                    </td>
                  ))}
                  <td className="px-3 py-2">
                    {margem(total(LUCRO_BRUTO), total(RECEITA_LIQUIDA))}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
