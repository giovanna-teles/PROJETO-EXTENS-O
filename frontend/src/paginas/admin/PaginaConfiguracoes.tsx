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
import { centavosParaReais, reaisParaCentavos } from "../../utilitarios/dinheiro";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarCep } from "../../utilitarios/formatacao";
import { mascararCep } from "../../utilitarios/mascaras";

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
      className="space-y-4 rounded-xl bg-white p-4 shadow-sm"
    >
      <h2 className="text-xl font-bold text-primaria-900">Regras da loja</h2>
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
      className="space-y-3 rounded-xl bg-white p-4 shadow-sm"
    >
      <h2 id="titulo-tabela-frete" className="text-xl font-bold text-primaria-900">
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
          <thead className="bg-slate-100 text-slate-700">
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
  const pronto = Boolean(configuracoes.dados && tabela.dados);

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold text-primaria-900">Configurações</h1>
      {(configuracoes.erro || tabela.erro) && (
        <Alerta tipo="erro">{configuracoes.erro ?? tabela.erro}</Alerta>
      )}
      {!pronto ? (
        <Carregando />
      ) : (
        <>
          {configuracoes.dados && <ConfiguracoesGerais inicial={configuracoes.dados} />}
          {tabela.dados && <TabelaFrete inicial={tabela.dados} />}
        </>
      )}
    </div>
  );
}
