import { useState } from "react";
import type { FormEvent } from "react";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminVendas } from "../../servicos/adminVendas";
import type { Cupom, CupomEntrada } from "../../servicos/adminVendas";
import { adminCatalogo } from "../../servicos/catalogo";
import { centavosParaReais, reaisParaCentavos } from "../../utilitarios/dinheiro";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

const paraLocal = (iso: string | null) => {
  if (!iso) return "";
  const d = new Date(iso);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};

function descreverValor(c: Cupom) {
  return c.tipo === "PERCENTUAL" ? `${c.valor}%` : formatarMoeda(c.valor);
}

function FormularioCupom({
  inicial,
  aoSalvar,
  aoCancelar,
}: {
  inicial: Cupom | null;
  aoSalvar: (dados: CupomEntrada) => Promise<void>;
  aoCancelar: () => void;
}) {
  const categorias = useCarregar(adminCatalogo.categorias, []);
  const [tipo, setTipo] = useState(inicial?.tipo ?? "PERCENTUAL");
  const [escopo, setEscopo] = useState(inicial?.escopo ?? "TODOS");
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);

  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const texto = (c: string) => String(f.get(c) ?? "").trim();
    const valor =
      tipo === "PERCENTUAL" ? Number(texto("valor")) : reaisParaCentavos(texto("valor"));
    if (!valor || valor <= 0) {
      setErro(
        tipo === "PERCENTUAL" ? "Informe o percentual (1 a 100)." : "Informe o valor em reais.",
      );
      return;
    }
    const limite = (c: string) => (texto(c) ? Number(texto(c)) : null);
    setSalvando(true);
    setErro(null);
    try {
      await aoSalvar({
        codigo: texto("codigo"),
        descricao: texto("descricao") || null,
        tipo,
        valor,
        valido_de: texto("valido_de") ? new Date(texto("valido_de")).toISOString() : null,
        valido_ate: texto("valido_ate") ? new Date(texto("valido_ate")).toISOString() : null,
        valor_minimo_pedido_centavos: reaisParaCentavos(texto("minimo") || "0") ?? 0,
        limite_usos_total: limite("limite_total"),
        limite_usos_por_cliente: limite("limite_cliente"),
        escopo,
        categoria_ids: f.getAll("categoria_ids").map(Number),
        skus: texto("skus")
          .split(/[,\s]+/)
          .filter(Boolean),
        eh_ativo: f.get("eh_ativo") === "on",
      });
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form
      aria-label={inicial ? "Editar cupom" : "Novo cupom"}
      onSubmit={enviar}
      className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
    >
      {erro && (
        <Alerta tipo="erro" focar>
          {erro}
        </Alerta>
      )}
      <div className="grid gap-4 md:grid-cols-4">
        <Campo
          rotulo="Código"
          name="codigo"
          obrigatorio
          required
          pattern="[A-Za-z0-9_\-]{3,30}"
          defaultValue={inicial?.codigo}
          dica="3 a 30 letras/números"
        />
        <CampoSelecao
          rotulo="Tipo"
          value={tipo}
          onChange={(e) => setTipo(e.target.value as Cupom["tipo"])}
          opcoes={[
            { valor: "PERCENTUAL", texto: "Percentual (%)" },
            { valor: "VALOR_FIXO", texto: "Valor fixo (R$)" },
          ]}
        />
        <Campo
          rotulo={tipo === "PERCENTUAL" ? "Desconto (%)" : "Desconto (R$)"}
          name="valor"
          obrigatorio
          required
          inputMode="decimal"
          key={tipo}
          defaultValue={
            inicial && inicial.tipo === tipo
              ? tipo === "PERCENTUAL"
                ? String(inicial.valor)
                : centavosParaReais(inicial.valor)
              : ""
          }
        />
        <Campo
          rotulo="Pedido mínimo (R$)"
          name="minimo"
          inputMode="decimal"
          defaultValue={inicial ? centavosParaReais(inicial.valor_minimo_pedido_centavos) : ""}
        />
        <Campo
          rotulo="Descrição interna"
          name="descricao"
          maxLength={200}
          defaultValue={inicial?.descricao ?? ""}
          className="md:col-span-2"
        />
        <Campo
          rotulo="Válido a partir de"
          name="valido_de"
          type="datetime-local"
          defaultValue={paraLocal(inicial?.valido_de ?? null)}
        />
        <Campo
          rotulo="Válido até"
          name="valido_ate"
          type="datetime-local"
          defaultValue={paraLocal(inicial?.valido_ate ?? null)}
        />
        <Campo
          rotulo="Limite total de usos"
          name="limite_total"
          type="number"
          min={1}
          defaultValue={inicial?.limite_usos_total ?? ""}
          dica="Vazio = sem limite"
        />
        <Campo
          rotulo="Limite por cliente"
          name="limite_cliente"
          type="number"
          min={1}
          defaultValue={inicial?.limite_usos_por_cliente ?? ""}
          dica="Vazio = sem limite"
        />
        <CampoSelecao
          rotulo="Vale para"
          value={escopo}
          onChange={(e) => setEscopo(e.target.value as Cupom["escopo"])}
          className="md:col-span-2"
          opcoes={[
            { valor: "TODOS", texto: "Todo o catálogo" },
            { valor: "CATEGORIAS", texto: "Categorias escolhidas" },
            { valor: "PRODUTOS", texto: "Produtos escolhidos (SKUs)" },
          ]}
        />
      </div>
      {escopo === "CATEGORIAS" && (
        <fieldset>
          <legend className="font-semibold text-slate-800">Categorias</legend>
          <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {(categorias.dados ?? []).map((c) => (
              <CaixaSelecao
                key={c.id}
                name="categoria_ids"
                value={String(c.id)}
                defaultChecked={inicial?.categoria_ids.includes(c.id)}
              >
                {c.nome}
              </CaixaSelecao>
            ))}
          </div>
        </fieldset>
      )}
      {escopo === "PRODUTOS" && (
        <Campo
          rotulo="SKUs dos produtos"
          name="skus"
          defaultValue={inicial?.skus.join(", ") ?? ""}
          dica="Separe por vírgula. Ex.: ELC-A32, ELC-B50"
        />
      )}
      <CaixaSelecao name="eh_ativo" defaultChecked={inicial?.eh_ativo ?? true}>
        Ativo
      </CaixaSelecao>
      <div className="flex gap-2">
        <Botao type="submit" carregando={salvando}>
          Salvar cupom
        </Botao>
        <Botao variante="fantasma" onClick={aoCancelar}>
          Cancelar
        </Botao>
      </div>
    </form>
  );
}

export function PaginaCupons() {
  useTituloPagina("Cupons");
  const { dados, erro, carregando, recarregar } = useCarregar(adminVendas.cupons, []);
  const [editando, setEditando] = useState<Cupom | "novo" | null>(null);
  const [mensagem, setMensagem] = useState<Mensagem>(null);

  const salvar = async (valores: CupomEntrada) => {
    if (editando === "novo") await adminVendas.criarCupom(valores);
    else if (editando) await adminVendas.atualizarCupom(editando.id, valores);
    setEditando(null);
    setMensagem({ tipo: "sucesso", texto: `Cupom ${valores.codigo.toUpperCase()} salvo.` });
    recarregar();
  };

  const remover = async (cupom: Cupom) => {
    try {
      await adminVendas.removerCupom(cupom.id);
      setMensagem({ tipo: "sucesso", texto: `Cupom ${cupom.codigo} excluído.` });
      recarregar();
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  return (
    <section aria-labelledby="titulo-cupons" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1
          id="titulo-cupons"
          className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
        >
          Cupons
        </h1>
        {!editando && <Botao onClick={() => setEditando("novo")}>Novo cupom</Botao>}
      </div>
      {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
      {editando && (
        <FormularioCupom
          key={editando === "novo" ? "novo" : editando.id}
          inicial={editando === "novo" ? null : editando}
          aoSalvar={salvar}
          aoCancelar={() => setEditando(null)}
        />
      )}
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados &&
        (dados.length === 0 ? (
          <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
            Nenhum cupom cadastrado.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Cupons cadastrados</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th scope="col" className="px-3 py-3">
                    Código
                  </th>
                  <th scope="col" className="px-3 py-3">
                    Desconto
                  </th>
                  <th scope="col" className="px-3 py-3">
                    Validade
                  </th>
                  <th scope="col" className="px-3 py-3">
                    Usos
                  </th>
                  <th scope="col" className="px-3 py-3">
                    Situação
                  </th>
                  <th scope="col" className="px-3 py-3">
                    Ações
                  </th>
                </tr>
              </thead>
              <tbody>
                {dados.map((c) => (
                  <tr key={c.id} className="border-t border-slate-200">
                    <td className="px-3 py-3 font-semibold">{c.codigo}</td>
                    <td className="px-3 py-3">
                      {descreverValor(c)}
                      {c.escopo !== "TODOS" && (
                        <span className="block text-slate-600">
                          {c.escopo === "CATEGORIAS" ? "Categorias" : "Produtos"} específicos
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      {c.valido_ate ? `até ${formatarDataHora(c.valido_ate)}` : "Sem prazo"}
                    </td>
                    <td className="px-3 py-3">
                      {c.usos_realizados}
                      {c.limite_usos_total ? ` / ${c.limite_usos_total}` : ""}
                    </td>
                    <td className="px-3 py-3">{c.eh_ativo ? "Ativo" : "Inativo"}</td>
                    <td className="flex flex-wrap gap-2 px-3 py-3">
                      <button
                        type="button"
                        className="font-semibold text-primaria-700 underline"
                        onClick={() => setEditando(c)}
                      >
                        Editar <span className="sr-only">{c.codigo}</span>
                      </button>
                      <button
                        type="button"
                        className="font-semibold text-perigo-700 underline"
                        onClick={() => remover(c)}
                      >
                        Excluir <span className="sr-only">{c.codigo}</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </section>
  );
}
