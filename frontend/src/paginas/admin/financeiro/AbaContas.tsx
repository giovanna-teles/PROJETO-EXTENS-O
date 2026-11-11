import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { CaixaSelecao } from "../../../componentes/formulario/CaixaSelecao";
import { CLASSE_ENTRADA, Campo } from "../../../componentes/formulario/Campo";
import { CampoSelecao } from "../../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../../componentes/ui/Alerta";
import { Botao } from "../../../componentes/ui/Botao";
import { Carregando } from "../../../componentes/ui/Carregando";
import { Paginacao } from "../../../componentes/ui/Paginacao";
import { useCarregar } from "../../../hooks/useCarregar";
import { ErroApi } from "../../../servicos/api";
import { NOMES_SITUACAO, financeiroApi, hojeIso } from "../../../servicos/financeiro";
import type { Lancamento, TipoLancamento } from "../../../servicos/financeiro";
import { reaisParaCentavos } from "../../../utilitarios/dinheiro";
import { mensagemErro } from "../../../utilitarios/erros";
import { formatarData, formatarMoeda } from "../../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

const CORES_SITUACAO: Record<Lancamento["situacao"], string> = {
  ABERTA: "text-slate-800",
  VENCIDA: "font-bold text-perigo-700",
  PAGA: "text-sucesso-700",
  CANCELADA: "text-slate-600 line-through",
};

function Resumo({ versao }: { versao: number }) {
  const { dados } = useCarregar((signal) => financeiroApi.resumo(signal), [versao]);
  if (!dados) return null;
  const cartoes = [
    { rotulo: "A receber (a vencer)", valor: dados.receber_a_vencer_centavos, alerta: false },
    { rotulo: "A receber vencido", valor: dados.receber_vencido_centavos, alerta: true },
    { rotulo: "A pagar (a vencer)", valor: dados.pagar_a_vencer_centavos, alerta: false },
    { rotulo: "A pagar vencido", valor: dados.pagar_vencido_centavos, alerta: true },
  ];
  return (
    <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {cartoes.map((c) => (
        <div key={c.rotulo} className="rounded-xl bg-white p-4 shadow-sm">
          <dt className="text-sm text-slate-700">{c.rotulo}</dt>
          <dd
            className={`text-xl font-bold ${c.alerta && c.valor > 0 ? "text-perigo-700" : "text-primaria-900"}`}
          >
            {formatarMoeda(c.valor)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function NovoLancamento({ aoCriar }: { aoCriar: () => void }) {
  const [aberto, setAberto] = useState(false);
  const [tipo, setTipo] = useState<TipoLancamento>("PAGAR");
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [salvando, setSalvando] = useState(false);
  const categorias = useCarregar((signal) => financeiroApi.categorias(signal), []);
  const fornecedores = useCarregar((signal) => financeiroApi.fornecedores(signal), []);

  const opcoesCategoria = (categorias.dados ?? [])
    .filter((c) => c.eh_ativo && c.tipo === (tipo === "RECEBER" ? "RECEITA" : "DESPESA"))
    .map((c) => ({ valor: String(c.id), texto: c.nome }));

  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const texto = (c: string) => String(f.get(c) ?? "").trim();
    const valor = reaisParaCentavos(texto("valor"));
    if (valor === null || valor <= 0) {
      setErros({ valor_centavos: "Informe o valor no formato 1.234,56." });
      setMensagem({ tipo: "erro", texto: "Verifique os campos informados." });
      return;
    }
    setSalvando(true);
    setErros({});
    try {
      await financeiroApi.criar({
        tipo,
        descricao: texto("descricao"),
        categoria_id: Number(texto("categoria_id")),
        valor_centavos: valor,
        vencimento_em: texto("vencimento_em"),
        competencia_em: texto("competencia_em") || null,
        fornecedor_id: texto("fornecedor_id") ? Number(texto("fornecedor_id")) : null,
        recorrencia: f.get("mensal") === "on" ? "MENSAL" : "NENHUMA",
        observacao: texto("observacao") || null,
      });
      setMensagem({ tipo: "sucesso", texto: "Lançamento criado." });
      setAberto(false);
      aoCriar();
    } catch (falha) {
      if (falha instanceof ErroApi) {
        setErros(Object.fromEntries(falha.detalhes.map((d) => [d.campo, d.mensagem])));
      }
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };

  if (!aberto)
    return (
      <div className="space-y-2">
        {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
        <Botao onClick={() => setAberto(true)}>Novo lançamento</Botao>
      </div>
    );
  return (
    <form
      aria-label="Novo lançamento"
      onSubmit={salvar}
      noValidate
      className="grid gap-4 rounded-xl bg-white p-4 shadow-sm md:grid-cols-2"
    >
      <div className="md:col-span-2">
        {mensagem && (
          <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
            {mensagem.texto}
          </Alerta>
        )}
      </div>
      <fieldset className="md:col-span-2">
        <legend className="font-semibold">Tipo</legend>
        <div className="mt-1 flex gap-6">
          {(["PAGAR", "RECEBER"] as const).map((t) => (
            <label key={t} className="flex items-center gap-2">
              <input type="radio" name="tipo" checked={tipo === t} onChange={() => setTipo(t)} />
              {t === "PAGAR" ? "Conta a pagar" : "Conta a receber"}
            </label>
          ))}
        </div>
      </fieldset>
      <Campo
        rotulo="Descrição"
        name="descricao"
        obrigatorio
        maxLength={200}
        erro={erros.descricao}
        className="md:col-span-2"
      />
      <CampoSelecao
        key={tipo}
        rotulo="Categoria"
        name="categoria_id"
        obrigatorio
        opcoes={opcoesCategoria}
        erro={erros.categoria_id}
      />
      <CampoSelecao
        rotulo="Fornecedor (opcional)"
        name="fornecedor_id"
        opcoes={[
          { valor: "", texto: "Nenhum" },
          ...(fornecedores.dados ?? [])
            .filter((x) => x.eh_ativo)
            .map((x) => ({ valor: String(x.id), texto: x.razao_social })),
        ]}
        erro={erros.fornecedor_id}
      />
      <Campo
        rotulo="Valor (R$)"
        name="valor"
        obrigatorio
        inputMode="decimal"
        erro={erros.valor_centavos}
      />
      <Campo
        rotulo="Vencimento"
        name="vencimento_em"
        type="date"
        obrigatorio
        defaultValue={hojeIso()}
        erro={erros.vencimento_em}
      />
      <Campo
        rotulo="Competência (opcional)"
        name="competencia_em"
        type="date"
        dica="Mês em que a receita/despesa conta na DRE. Em branco = vencimento."
      />
      <div className="flex items-end">
        <CaixaSelecao name="mensal">Repetir todo mês (mantém 3 meses à frente)</CaixaSelecao>
      </div>
      <div className="md:col-span-2">
        <label htmlFor="observacao-lancamento" className="mb-1 block font-semibold">
          Observação (opcional)
        </label>
        <textarea
          id="observacao-lancamento"
          name="observacao"
          rows={2}
          maxLength={500}
          className={CLASSE_ENTRADA}
        />
      </div>
      <div className="flex flex-wrap gap-2 md:col-span-2">
        <Botao type="submit" carregando={salvando}>
          Salvar lançamento
        </Botao>
        <Botao variante="fantasma" onClick={() => setAberto(false)}>
          Voltar
        </Botao>
      </div>
    </form>
  );
}

function AcoesLancamento({
  lancamento,
  aoAtualizar,
}: {
  lancamento: Lancamento;
  aoAtualizar: (m: Mensagem) => void;
}) {
  const [modo, setModo] = useState<"baixar" | "cancelar" | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const aberta = lancamento.situacao === "ABERTA" || lancamento.situacao === "VENCIDA";
  const descricao = `${lancamento.descricao} (${formatarMoeda(lancamento.valor_centavos)})`;

  const executar = async (acao: () => Promise<unknown>, sucesso: string) => {
    setEnviando(true);
    setErro(null);
    try {
      await acao();
      setModo(null);
      aoAtualizar({ tipo: "sucesso", texto: sucesso });
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setEnviando(false);
    }
  };

  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    if (modo === "baixar") {
      const textoValor = String(f.get("valor_pago") ?? "").trim();
      const valor = textoValor ? reaisParaCentavos(textoValor) : null;
      if (textoValor && valor === null) {
        setErro("Valor pago inválido. Use o formato 1.234,56.");
        return;
      }
      await executar(
        () => financeiroApi.baixar(lancamento.id, String(f.get("pago_em")), valor),
        `“${lancamento.descricao}” marcado como ${lancamento.tipo === "PAGAR" ? "pago" : "recebido"}.`,
      );
    } else {
      await executar(
        () => financeiroApi.cancelar(lancamento.id, String(f.get("motivo") ?? "").trim()),
        `“${lancamento.descricao}” cancelado.`,
      );
    }
  };

  if (lancamento.eh_automatico) return <span className="text-sm text-slate-600">Automático</span>;
  if (modo === null)
    return (
      <div className="flex flex-wrap gap-2">
        {aberta && (
          <Botao className="px-3 py-1 text-sm" onClick={() => setModo("baixar")}>
            {lancamento.tipo === "PAGAR" ? "Pagar" : "Receber"}
            <span className="sr-only"> {descricao}</span>
          </Botao>
        )}
        {lancamento.situacao !== "CANCELADA" && (
          <Botao
            variante="fantasma"
            className="px-3 py-1 text-sm"
            onClick={() => setModo("cancelar")}
          >
            Cancelar<span className="sr-only"> {descricao}</span>
          </Botao>
        )}
        {lancamento.recorrencia === "MENSAL" &&
          lancamento.lancamento_origem_id === null &&
          lancamento.recorrencia_ativa && (
            <Botao
              variante="fantasma"
              className="px-3 py-1 text-sm"
              carregando={enviando}
              onClick={() =>
                executar(
                  () => financeiroApi.encerrarRecorrencia(lancamento.id),
                  "Recorrência encerrada: os meses futuros em aberto foram cancelados.",
                )
              }
            >
              Encerrar recorrência<span className="sr-only"> {descricao}</span>
            </Botao>
          )}
      </div>
    );
  return (
    <form
      onSubmit={enviar}
      aria-label={`${modo === "baixar" ? "Baixar" : "Cancelar"} ${descricao}`}
      className="space-y-2"
    >
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {modo === "baixar" ? (
        <>
          <Campo
            rotulo={lancamento.tipo === "PAGAR" ? "Pago em" : "Recebido em"}
            name="pago_em"
            type="date"
            max={hojeIso()}
            defaultValue={hojeIso()}
            required
          />
          <Campo
            rotulo="Valor pago (R$)"
            name="valor_pago"
            inputMode="decimal"
            dica="Em branco = valor previsto. Informe se houve juros, multa ou desconto."
          />
        </>
      ) : (
        <Campo rotulo="Motivo do cancelamento" name="motivo" required minLength={5} />
      )}
      <div className="flex flex-wrap gap-2">
        <Botao type="submit" carregando={enviando} className="px-3 py-1 text-sm">
          Confirmar
        </Botao>
        <Botao variante="fantasma" className="px-3 py-1 text-sm" onClick={() => setModo(null)}>
          Voltar
        </Botao>
      </div>
    </form>
  );
}

/** RF-ADM-13/14: contas a pagar e a receber. */
export function AbaContas() {
  const [parametros, setParametros] = useSearchParams();
  const filtro = {
    tipo: parametros.get("tipo") ?? "",
    situacao: parametros.get("situacao") ?? "",
    busca: parametros.get("busca") ?? "",
    pagina: Number(parametros.get("pagina") ?? "1") || 1,
  };
  const [versao, setVersao] = useState(0);
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const { dados, erro, carregando } = useCarregar(
    (signal) => financeiroApi.listar(filtro, signal),
    [filtro.tipo, filtro.situacao, filtro.busca, filtro.pagina, versao],
  );
  const recarregar = () => setVersao((v) => v + 1);

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const novos: Record<string, string> = { aba: "contas" };
    for (const campo of ["tipo", "situacao", "busca"]) {
      const valor = String(f.get(campo) ?? "").trim();
      if (valor) novos[campo] = valor;
    }
    setParametros(novos);
  };

  return (
    <div className="space-y-6">
      <Resumo versao={versao} />
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <NovoLancamento aoCriar={recarregar} />
      <form
        role="search"
        aria-label="Filtrar lançamentos"
        onSubmit={filtrar}
        className="grid gap-4 rounded-xl bg-white p-4 shadow-sm md:grid-cols-4 md:items-end"
      >
        <CampoSelecao
          rotulo="Tipo"
          name="tipo"
          defaultValue={filtro.tipo}
          opcoes={[
            { valor: "", texto: "Todos" },
            { valor: "PAGAR", texto: "A pagar" },
            { valor: "RECEBER", texto: "A receber" },
          ]}
        />
        <CampoSelecao
          rotulo="Situação"
          name="situacao"
          defaultValue={filtro.situacao}
          opcoes={[
            { valor: "", texto: "Todas" },
            ...Object.entries(NOMES_SITUACAO).map(([valor, texto]) => ({ valor, texto })),
          ]}
        />
        <Campo rotulo="Buscar" name="busca" type="search" defaultValue={filtro.busca} />
        <Botao type="submit">Filtrar</Botao>
      </form>

      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados && !carregando && (
        <>
          {dados.itens.length === 0 ? (
            <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
              Nenhum lançamento encontrado.
            </p>
          ) : (
            <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
              <table className="w-full text-left">
                <caption className="sr-only">Lançamentos financeiros</caption>
                <thead className="bg-slate-100 text-sm text-slate-700">
                  <tr>
                    <th scope="col" className="px-4 py-3">
                      Vencimento
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Descrição
                    </th>
                    <th scope="col" className="px-4 py-3 text-right">
                      Valor
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Situação
                    </th>
                    <th scope="col" className="px-4 py-3">
                      <span className="sr-only">Ações</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {dados.itens.map((l) => (
                    <tr key={l.id} className="border-t border-slate-200 align-top">
                      <td className="px-4 py-3 whitespace-nowrap">
                        {formatarData(l.vencimento_em)}
                      </td>
                      <td className="px-4 py-3">
                        <span className="font-semibold">{l.descricao}</span>
                        <span className="block text-sm text-slate-600">
                          {l.tipo === "PAGAR" ? "A pagar" : "A receber"} · {l.categoria_nome}
                          {l.fornecedor_nome && ` · ${l.fornecedor_nome}`}
                          {l.recorrencia === "MENSAL" && " · mensal"}
                          {l.pedido_id !== null && l.pedido_numero && (
                            <>
                              {" · "}
                              <Link
                                to={`/admin/pedidos/${l.pedido_id}`}
                                className="font-semibold text-primaria-700 underline"
                              >
                                {l.pedido_numero}
                              </Link>
                            </>
                          )}
                        </span>
                        {l.motivo_cancelamento && (
                          <span className="block text-sm text-slate-600">
                            Motivo: {l.motivo_cancelamento}
                          </span>
                        )}
                      </td>
                      <td
                        className={`px-4 py-3 text-right whitespace-nowrap ${l.tipo === "PAGAR" ? "" : "text-sucesso-700"}`}
                      >
                        {l.tipo === "PAGAR" ? "− " : "+ "}
                        {formatarMoeda(l.valor_centavos)}
                        {l.valor_pago_centavos !== null &&
                          l.valor_pago_centavos !== l.valor_centavos && (
                            <span className="block text-sm text-slate-600">
                              pago {formatarMoeda(l.valor_pago_centavos)}
                            </span>
                          )}
                      </td>
                      <td className={`px-4 py-3 ${CORES_SITUACAO[l.situacao]}`}>
                        {NOMES_SITUACAO[l.situacao]}
                        {l.pago_em && (
                          <span className="block text-sm font-normal text-slate-600 no-underline">
                            em {formatarData(l.pago_em)}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <AcoesLancamento
                          lancamento={l}
                          aoAtualizar={(m) => {
                            setMensagem(m);
                            recarregar();
                          }}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Paginacao
            pagina={dados.pagina}
            totalPaginas={dados.total_paginas}
            total={dados.total}
            aoMudar={(nova) => {
              const novos = new URLSearchParams(parametros);
              novos.set("pagina", String(nova));
              setParametros(novos);
            }}
          />
        </>
      )}
    </div>
  );
}
