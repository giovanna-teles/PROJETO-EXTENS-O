import { useState } from "react";
import type { FormEvent } from "react";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { CLASSE_ENTRADA, Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminVendas } from "../../servicos/adminVendas";
import type { ConfiguracoesLoja, FaixaFrete } from "../../servicos/adminVendas";
import { ErroApi } from "../../servicos/api";
import { adminPedidos } from "../../servicos/pedidos";
import type { ConfiguracoesPagamento } from "../../servicos/pedidos";
import { centavosParaReais, reaisParaCentavos } from "../../utilitarios/dinheiro";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarCep } from "../../utilitarios/formatacao";
import { mascararCep } from "../../utilitarios/mascaras";
import { FormularioEmpresa } from "./FormularioEmpresa";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

function ConfiguracoesGerais({ inicial }: { inicial: ConfiguracoesLoja }) {
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [cep, setCep] = useState(inicial.cep_origem ? formatarCep(inicial.cep_origem) : "");
  const [salvando, setSalvando] = useState(false);

  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const reais = (c: string) => reaisParaCentavos(String(f.get(c) || "0"));
    const gratis = reais("frete_gratis");
    const minimo = reais("minimo");
    if (gratis === null || minimo === null) {
      setMensagem({ tipo: "erro", texto: "Use valores em reais, ex.: 300,00" });
      return;
    }
    setSalvando(true);
    try {
      await adminVendas.salvarConfiguracoes({
        cep_origem: cep.replace(/\D/g, "") || null,
        frete_gratis_ativo: f.get("frete_gratis_ativo") === "on",
        frete_gratis_valor_minimo_centavos: gratis,
        valor_minimo_pedido_centavos: minimo,
        provedor_frete: f.get("provedor_frete") as ConfiguracoesLoja["provedor_frete"],
      });
      setMensagem({ tipo: "sucesso", texto: "Configurações salvas." });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form
      aria-label="Configurações da loja"
      onSubmit={salvar}
      className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 className="text-lg font-semibold text-slate-900">Regras da loja</h2>
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        <Campo
          rotulo="CEP de origem (de onde os produtos saem)"
          value={cep}
          onChange={(e) => setCep(mascararCep(e.target.value))}
          inputMode="numeric"
          dica="Necessário para o Melhor Envio."
        />
        <Campo
          rotulo="Valor mínimo do pedido (R$)"
          name="minimo"
          inputMode="decimal"
          defaultValue={centavosParaReais(inicial.valor_minimo_pedido_centavos)}
          dica="0 = sem mínimo."
        />
        <div className="space-y-2">
          <CaixaSelecao name="frete_gratis_ativo" defaultChecked={inicial.frete_gratis_ativo}>
            Oferecer frete grátis
          </CaixaSelecao>
          <Campo
            rotulo="Frete grátis a partir de (R$)"
            name="frete_gratis"
            inputMode="decimal"
            defaultValue={centavosParaReais(inicial.frete_gratis_valor_minimo_centavos)}
            dica="A opção de entrega mais barata sai de graça."
          />
        </div>
        <CampoSelecao
          rotulo="Cálculo de frete"
          name="provedor_frete"
          defaultValue={inicial.provedor_frete}
          className="md:col-span-2"
          opcoes={[
            { valor: "tabela", texto: "Tabela de frete própria (abaixo)" },
            { valor: "melhor_envio", texto: "Melhor Envio (Correios e transportadoras)" },
          ]}
        />
        <p className="text-sm text-slate-700 md:self-end">
          Melhor Envio:{" "}
          {inicial.melhor_envio_configurado ? (
            <strong className="text-sucesso-700">
              token configurado ({inicial.melhor_envio_ambiente})
            </strong>
          ) : (
            <strong className="text-perigo-700">sem token</strong>
          )}
          . Se o Melhor Envio estiver fora do ar, a tabela própria é usada automaticamente.
        </p>
      </div>
      <Botao type="submit" carregando={salvando}>
        Salvar configurações
      </Botao>
    </form>
  );
}

/** RN-PAG-01: o admin escolhe quais formas de pagamento a loja aceita. */
function FormasPagamento({ inicial }: { inicial: ConfiguracoesPagamento }) {
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [salvando, setSalvando] = useState(false);

  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const texto = (c: string) => String(f.get(c) ?? "").trim() || null;
    const numero = (c: string) => Number(f.get(c) || 0);
    setSalvando(true);
    setErros({});
    try {
      await adminPedidos.salvarConfiguracoes({
        pix_manual_ativo: f.get("pix_manual_ativo") === "on",
        pix_chave: texto("pix_chave"),
        pix_titular: texto("pix_titular"),
        transferencia_ativa: f.get("transferencia_ativa") === "on",
        transferencia_instrucoes: texto("transferencia_instrucoes"),
        pix_automatico_ativo: f.get("pix_automatico_ativo") === "on",
        desconto_pix_percentual: numero("desconto_pix_percentual"),
        expiracao_pix_minutos: numero("expiracao_pix_minutos"),
        expiracao_transferencia_horas: numero("expiracao_transferencia_horas"),
      });
      setMensagem({ tipo: "sucesso", texto: "Formas de pagamento salvas." });
    } catch (falha) {
      if (falha instanceof ErroApi) {
        setErros(Object.fromEntries(falha.detalhes.map((d) => [d.campo, d.mensagem])));
      }
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form
      aria-label="Formas de pagamento"
      onSubmit={salvar}
      noValidate
      className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 className="text-lg font-semibold text-slate-900">Formas de pagamento</h2>
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <fieldset className="space-y-3 rounded-lg border border-slate-200 p-3">
        <legend className="px-1 font-bold">Pix pela chave (confirmação manual)</legend>
        <CaixaSelecao name="pix_manual_ativo" defaultChecked={inicial.pix_manual_ativo}>
          Aceitar Pix pela chave — o cliente envia o comprovante e você confirma
        </CaixaSelecao>
        <div className="grid gap-4 md:grid-cols-2">
          <Campo
            rotulo="Chave Pix"
            name="pix_chave"
            maxLength={77}
            defaultValue={inicial.pix_chave ?? ""}
            erro={erros.pix_chave}
          />
          <Campo
            rotulo="Titular da conta"
            name="pix_titular"
            maxLength={150}
            defaultValue={inicial.pix_titular ?? ""}
          />
        </div>
      </fieldset>
      <fieldset className="space-y-3 rounded-lg border border-slate-200 p-3">
        <legend className="px-1 font-bold">Transferência bancária (confirmação manual)</legend>
        <CaixaSelecao name="transferencia_ativa" defaultChecked={inicial.transferencia_ativa}>
          Aceitar TED/depósito
        </CaixaSelecao>
        <div>
          <label htmlFor="transferencia_instrucoes" className="mb-1 block font-semibold">
            Dados bancários exibidos ao cliente
          </label>
          <textarea
            id="transferencia_instrucoes"
            name="transferencia_instrucoes"
            rows={3}
            maxLength={500}
            defaultValue={inicial.transferencia_instrucoes ?? ""}
            aria-invalid={erros.transferencia_instrucoes ? true : undefined}
            aria-describedby={
              erros.transferencia_instrucoes ? "transferencia_instrucoes-erro" : undefined
            }
            className={CLASSE_ENTRADA}
          />
          {erros.transferencia_instrucoes && (
            <p
              id="transferencia_instrucoes-erro"
              className="mt-1 text-sm font-semibold text-perigo-700"
            >
              {erros.transferencia_instrucoes}
            </p>
          )}
        </div>
      </fieldset>
      <fieldset className="space-y-3 rounded-lg border border-slate-200 p-3">
        <legend className="px-1 font-bold">Pix automático (gateway)</legend>
        <CaixaSelecao
          name="pix_automatico_ativo"
          defaultChecked={inicial.pix_automatico_ativo}
          disabled={!inicial.gateway_disponivel}
          erro={erros.pix_automatico_ativo}
        >
          Aceitar Pix com confirmação automática
        </CaixaSelecao>
        <p className="text-sm text-slate-700">
          {inicial.gateway_disponivel
            ? "Gateway disponível neste servidor."
            : "Nenhum gateway contratado ainda (pendência P-06). Use o Pix pela chave."}
        </p>
      </fieldset>
      <div className="grid gap-4 md:grid-cols-3">
        <Campo
          rotulo="Desconto no Pix (%)"
          name="desconto_pix_percentual"
          type="number"
          min={0}
          max={30}
          defaultValue={inicial.desconto_pix_percentual}
          dica="Sobre o valor dos produtos (não sobre o frete). 0 a 30%."
        />
        <Campo
          rotulo="Prazo para pagar o Pix (minutos)"
          name="expiracao_pix_minutos"
          type="number"
          min={10}
          max={1440}
          defaultValue={inicial.expiracao_pix_minutos}
          dica="Depois disso o pedido é cancelado e o estoque liberado."
        />
        <Campo
          rotulo="Prazo para transferência (horas)"
          name="expiracao_transferencia_horas"
          type="number"
          min={1}
          max={240}
          defaultValue={inicial.expiracao_transferencia_horas}
        />
      </div>
      <Botao type="submit" carregando={salvando}>
        Salvar formas de pagamento
      </Botao>
    </form>
  );
}

type LinhaFrete = { servico: string; uf: string; peso: string; preco: string; prazo: string };

function TabelaFrete({ inicial }: { inicial: FaixaFrete[] }) {
  const paraLinha = (f: FaixaFrete): LinhaFrete => ({
    servico: f.servico, uf: f.uf, peso: String(f.peso_maximo_gramas),
    preco: centavosParaReais(f.preco_centavos), prazo: String(f.prazo_dias_uteis),
  }); // prettier-ignore
  const [linhas, setLinhas] = useState<LinhaFrete[]>(inicial.map(paraLinha));
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [salvando, setSalvando] = useState(false);

  const alterar = (indice: number, campo: keyof LinhaFrete, valor: string) =>
    setLinhas((atuais) => atuais.map((l, i) => (i === indice ? { ...l, [campo]: valor } : l)));

  const salvar = async () => {
    const faixas: FaixaFrete[] = [];
    for (const [i, l] of linhas.entries()) {
      const preco = reaisParaCentavos(l.preco || "0");
      if (!l.servico.trim() || !Number(l.peso) || !Number(l.prazo) || preco === null) {
        setMensagem({
          tipo: "erro",
          texto: `Linha ${i + 1}: preencha serviço, peso, preço e prazo.`,
        });
        return;
      }
      faixas.push({
        servico: l.servico,
        uf: l.uf || "*",
        peso_maximo_gramas: Number(l.peso),
        preco_centavos: preco,
        prazo_dias_uteis: Number(l.prazo),
      });
    }
    setSalvando(true);
    try {
      setLinhas((await adminVendas.salvarTabelaFrete(faixas)).map(paraLinha));
      setMensagem({ tipo: "sucesso", texto: "Tabela de frete salva." });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };

  const celula = (indice: number, campo: keyof LinhaFrete, rotulo: string, extra: object = {}) => (
    <td className="px-2 py-1">
      <input
        aria-label={`${rotulo} — linha ${indice + 1}`}
        className={CLASSE_ENTRADA}
        value={linhas[indice]?.[campo] ?? ""}
        onChange={(e) => alterar(indice, campo, e.target.value)}
        {...extra}
      />
    </td>
  );

  return (
    <section
      aria-labelledby="titulo-tabela-frete"
      className="space-y-3 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 id="titulo-tabela-frete" className="text-lg font-semibold text-slate-900">
        Tabela de frete própria
      </h2>
      <p className="text-sm text-slate-700">
        Para cada serviço, vale a linha da UF do cliente (ou “*” para todas) com o menor peso máximo
        que comporte o pedido.
      </p>
      {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-sm">
          <caption className="sr-only">Faixas de frete</caption>
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th scope="col" className="px-2 py-2">
                Serviço
              </th>
              <th scope="col" className="px-2 py-2">
                UF
              </th>
              <th scope="col" className="px-2 py-2">
                Peso até (g)
              </th>
              <th scope="col" className="px-2 py-2">
                Preço (R$)
              </th>
              <th scope="col" className="px-2 py-2">
                Prazo (dias úteis)
              </th>
              <th scope="col" className="px-2 py-2">
                <span className="sr-only">Ações</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {linhas.map((_, i) => (
              <tr key={i} className="border-t border-slate-200">
                {celula(i, "servico", "Serviço")}
                {celula(i, "uf", "UF", { maxLength: 2, className: `${CLASSE_ENTRADA} w-16` })}
                {celula(i, "peso", "Peso até", { inputMode: "numeric" })}
                {celula(i, "preco", "Preço", { inputMode: "decimal" })}
                {celula(i, "prazo", "Prazo", { inputMode: "numeric" })}
                <td className="px-2 py-1">
                  <button
                    type="button"
                    className="font-semibold text-perigo-700 underline"
                    onClick={() => setLinhas((a) => a.filter((__, j) => j !== i))}
                  >
                    Remover <span className="sr-only">linha {i + 1}</span>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap gap-2">
        <Botao
          variante="fantasma"
          onClick={() =>
            setLinhas((a) => [...a, { servico: "", uf: "*", peso: "", preco: "", prazo: "" }])
          }
        >
          Adicionar linha
        </Botao>
        <Botao carregando={salvando} onClick={salvar}>
          Salvar tabela de frete
        </Botao>
      </div>
    </section>
  );
}

export function PaginaConfiguracoes() {
  useTituloPagina("Configurações");
  const configuracoes = useCarregar(adminVendas.configuracoes, []);
  const tabela = useCarregar(adminVendas.tabelaFrete, []);
  const pagamento = useCarregar(adminPedidos.configuracoes, []);
  const pronto = Boolean(configuracoes.dados && tabela.dados && pagamento.dados);
  const erro = configuracoes.erro ?? tabela.erro ?? pagamento.erro;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Configurações
      </h1>
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {!pronto ? (
        <Carregando />
      ) : (
        <>
          {configuracoes.dados && <ConfiguracoesGerais inicial={configuracoes.dados} />}
          {pagamento.dados && <FormasPagamento inicial={pagamento.dados} />}
          {tabela.dados && <TabelaFrete inicial={tabela.dados} />}
          <FormularioEmpresa />
        </>
      )}
    </div>
  );
}
