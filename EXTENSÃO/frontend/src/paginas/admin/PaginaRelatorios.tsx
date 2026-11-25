import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { useSearchParams } from "react-router";

import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { relatoriosApi } from "../../servicos/relatorios";
import type {
  FiltroRelatorio,
  FormatoArquivo,
  Relatorio,
  ResultadoImportacao,
  TipoColuna,
} from "../../servicos/relatorios";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarData, formatarMoeda } from "../../utilitarios/formatacao";

const CLASSE_LINK =
  "inline-block rounded-lg border border-primaria-600 bg-white px-4 py-2 font-semibold text-primaria-700 hover:bg-primaria-50";

function hoje(deslocamentoDias = 0, inicioDoMes = false): string {
  const data = new Date();
  if (inicioDoMes) data.setDate(1);
  data.setDate(data.getDate() + deslocamentoDias);
  return new Date(data.getTime() - data.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

function formatar(tipo: TipoColuna, valor: string | number | null | undefined): string {
  if (valor === null || valor === undefined || valor === "") return "";
  if (tipo === "moeda") return formatarMoeda(Number(valor));
  if (tipo === "percentual") return `${Number(valor).toFixed(1).replace(".", ",")}%`;
  if (tipo === "inteiro") return Number(valor).toLocaleString("pt-BR");
  if (tipo === "data") return formatarData(String(valor));
  return String(valor);
}

function TabelaRelatorio({ relatorio }: { relatorio: Relatorio }) {
  const numerica = (tipo: TipoColuna) =>
    tipo === "moeda" || tipo === "percentual" || tipo === "inteiro";
  return (
    <div className="space-y-3">
      <p className="text-slate-700">
        <strong>{relatorio.codigo}</strong> · {relatorio.titulo} · {relatorio.periodo}
      </p>
      {relatorio.linhas.length === 0 ? (
        <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
          Nenhum registro no período.
        </p>
      ) : (
        <div
          className="overflow-x-auto rounded-xl bg-white shadow-sm"
          // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- área rolável: WCAG 2.1.1 (axe scrollable-region-focusable)
          tabIndex={0}
          role="region"
          aria-label={`Tabela do ${relatorio.codigo} (role para os lados se necessário)`}
        >
          <table className="w-full text-left text-sm">
            <caption className="sr-only">{relatorio.titulo}</caption>
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                {relatorio.colunas.map((c) => (
                  <th
                    key={c.chave}
                    scope="col"
                    className={`px-3 py-2 ${numerica(c.tipo) ? "text-right" : ""}`}
                  >
                    {c.titulo}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {relatorio.linhas.map((linha, i) => (
                <tr key={i} className="border-t border-slate-200">
                  {relatorio.colunas.map((c) => (
                    <td
                      key={c.chave}
                      className={`px-3 py-2 ${numerica(c.tipo) ? "text-right whitespace-nowrap" : ""}`}
                    >
                      {formatar(c.tipo, linha[c.chave])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
            {relatorio.totais && (
              <tfoot className="border-t-2 border-slate-300 bg-slate-50 font-bold">
                <tr>
                  {relatorio.colunas.map((c) => (
                    <td
                      key={c.chave}
                      className={`px-3 py-2 ${numerica(c.tipo) ? "text-right whitespace-nowrap" : ""}`}
                    >
                      {formatar(c.tipo, relatorio.totais?.[c.chave])}
                    </td>
                  ))}
                </tr>
              </tfoot>
            )}
          </table>
        </div>
      )}
      {relatorio.observacoes.map((o) => (
        <p key={o} className="text-sm text-slate-700">
          {o}
        </p>
      ))}
    </div>
  );
}

function PlanilhaProdutos() {
  const entrada = useRef<HTMLInputElement>(null);
  const [resultado, setResultado] = useState<ResultadoImportacao | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const enviar = async (simular: boolean) => {
    const arquivo = entrada.current?.files?.[0];
    if (!arquivo) {
      setErro("Escolha a planilha (.xlsx ou .csv).");
      return;
    }
    setEnviando(true);
    setErro(null);
    try {
      setResultado(await relatoriosApi.importarProdutos(arquivo, simular));
    } catch (falha) {
      setErro(mensagemErro(falha));
      setResultado(null);
    } finally {
      setEnviando(false);
    }
  };

  const podeGravar = resultado !== null && !resultado.aplicado && resultado.erros.length === 0;
  return (
    <section
      aria-labelledby="titulo-planilha"
      className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 id="titulo-planilha" className="text-lg font-semibold text-slate-900">
        Planilha de produtos
      </h2>
      <p className="text-slate-700">
        Exporte a planilha, altere ou inclua produtos e importe de volta. SKU existente é atualizado
        (célula vazia mantém o valor); SKU novo é criado. Categoria e marca precisam existir. O
        estoque não é importado: use as entradas de estoque.
      </p>
      <p className="flex flex-wrap gap-3">
        <a href={relatoriosApi.urlExportarProdutos("xlsx")} className={CLASSE_LINK}>
          Exportar produtos (Excel)
        </a>
        <a href={relatoriosApi.urlExportarProdutos("csv")} className={CLASSE_LINK}>
          Exportar produtos (CSV)
        </a>
      </p>
      <div>
        <label htmlFor="planilha-produtos" className="block font-semibold">
          Planilha para importar (.xlsx ou .csv, até 5 MB)
        </label>
        <input
          ref={entrada}
          id="planilha-produtos"
          type="file"
          accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
          onChange={() => setResultado(null)}
          className="mt-1 block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-primaria-50 file:px-4 file:py-2 file:font-semibold file:text-primaria-700"
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Botao carregando={enviando} onClick={() => enviar(true)}>
          Conferir planilha (prévia)
        </Botao>
        {podeGravar && (
          <Botao variante="secundario" carregando={enviando} onClick={() => enviar(false)}>
            Gravar {resultado.novos + resultado.atualizados} produto(s)
          </Botao>
        )}
      </div>
      {erro && (
        <Alerta tipo="erro" focar>
          {erro}
        </Alerta>
      )}
      {resultado && (
        <div className="space-y-2">
          <Alerta
            tipo={resultado.erros.length ? "erro" : resultado.aplicado ? "sucesso" : "info"}
            focar
          >
            {resultado.aplicado
              ? `Importação concluída: ${resultado.novos} criado(s) e ${resultado.atualizados} atualizado(s).`
              : resultado.erros.length
                ? `${resultado.erros.length} linha(s) com erro — nada foi gravado. Corrija e confira de novo.`
                : `Prévia ok: ${resultado.novos} produto(s) novo(s) e ${resultado.atualizados} atualização(ões). Nada foi gravado ainda.`}
          </Alerta>
          {resultado.erros.length > 0 && (
            <ul className="space-y-1 text-sm">
              {resultado.erros.map((e) => (
                <li key={e.linha}>
                  <strong>
                    Linha {e.linha}
                    {e.sku && ` (SKU ${e.sku})`}:
                  </strong>{" "}
                  {e.mensagens.join(" ")}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}

/** RF-ADM-19: relatórios REL-01..15 com exportação em Excel, CSV e PDF. */
export function PaginaRelatorios() {
  useTituloPagina("Relatórios");
  const catalogo = useCarregar((signal) => relatoriosApi.catalogo(signal), []);
  const [parametros, setParametros] = useSearchParams();
  const codigo = parametros.get("codigo") ?? "REL-01";
  const filtro: FiltroRelatorio = {
    inicio: parametros.get("inicio") ?? hoje(0, true),
    fim: parametros.get("fim") ?? hoje(),
    opcao: parametros.get("opcao") ?? "",
  };
  const definicao = catalogo.dados?.find((d) => d.codigo === codigo);
  const relatorio = useCarregar(
    (signal) => relatoriosApi.gerar(codigo, filtro, signal),
    [codigo, filtro.inicio, filtro.fim, filtro.opcao],
  );

  const aplicar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const novos: Record<string, string> = { codigo: String(f.get("codigo")) };
    for (const campo of ["inicio", "fim", "opcao"]) {
      const valor = String(f.get(campo) ?? "");
      if (valor) novos[campo] = valor;
    }
    setParametros(novos);
  };

  const baixar = (formato: FormatoArquivo) => relatoriosApi.urlArquivo(codigo, filtro, formato);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Relatórios
      </h1>
      {catalogo.erro && <Alerta tipo="erro">{catalogo.erro}</Alerta>}
      {catalogo.dados && (
        <form
          aria-label="Escolher relatório"
          onSubmit={aplicar}
          className="grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-5 md:items-end"
        >
          <CampoSelecao
            key={`rel-${codigo}`}
            rotulo="Relatório"
            name="codigo"
            defaultValue={codigo}
            className="md:col-span-2"
            opcoes={catalogo.dados.map((d) => ({
              valor: d.codigo,
              texto: `${d.codigo} — ${d.titulo}`,
            }))}
          />
          <Campo
            key={`ini-${filtro.inicio}`}
            rotulo="De"
            name="inicio"
            type="date"
            defaultValue={filtro.inicio}
            disabled={definicao ? !definicao.usa_periodo : false}
          />
          <Campo
            key={`fim-${filtro.fim}`}
            rotulo="Até"
            name="fim"
            type="date"
            defaultValue={filtro.fim}
            disabled={definicao ? !definicao.usa_periodo : false}
          />
          {definicao && definicao.opcoes.length > 0 ? (
            <CampoSelecao
              key={`op-${codigo}`}
              rotulo={definicao.nome_opcao === "visao" ? "Visão" : "Agrupar por"}
              name="opcao"
              defaultValue={filtro.opcao}
              opcoes={definicao.opcoes.map((o) => ({ valor: o.valor, texto: o.rotulo }))}
            />
          ) : (
            <div />
          )}
          <div className="md:col-span-5">
            {definicao && <p className="mb-2 text-sm text-slate-700">{definicao.descricao}</p>}
            <Botao type="submit">Gerar relatório</Botao>
          </div>
        </form>
      )}
      <p className="flex flex-wrap gap-3" aria-label="Baixar o relatório">
        <a href={baixar("xlsx")} className={CLASSE_LINK}>
          Baixar Excel
        </a>
        <a href={baixar("csv")} className={CLASSE_LINK}>
          Baixar CSV
        </a>
        <a href={baixar("pdf")} className={CLASSE_LINK}>
          Baixar PDF
        </a>
      </p>
      {relatorio.carregando && <Carregando />}
      {relatorio.erro && <Alerta tipo="erro">{relatorio.erro}</Alerta>}
      {relatorio.dados && !relatorio.carregando && <TabelaRelatorio relatorio={relatorio.dados} />}
      <PlanilhaProdutos />
    </div>
  );
}
