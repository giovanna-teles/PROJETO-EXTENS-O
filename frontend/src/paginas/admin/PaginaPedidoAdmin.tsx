import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router";

import { CLASSE_ENTRADA } from "../../componentes/formulario/Campo";
import {
  EnderecoEntrega,
  EtiquetaStatus,
  ItensPedido,
  LinhaDoTempo,
  ValoresPedido,
} from "../../componentes/pedidos/ComponentesPedido";
import {
  AlertasPosVenda,
  SecaoDevolucoes,
  SecaoEnvio,
  SecaoEstornos,
  SecaoNfe,
} from "../../componentes/pedidos/PosVendaAdmin";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import {
  NOMES_FORMA_PAGAMENTO,
  NOMES_STATUS_PAGAMENTO,
  adminPedidos,
} from "../../servicos/pedidos";
import type { PedidoAdmin } from "../../servicos/pedidos";
import { mensagemErro } from "../../utilitarios/erros";
import {
  formatarCnpj,
  formatarCpf,
  formatarDataHora,
  formatarMoeda,
  formatarTelefone,
} from "../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;
type Acao = "confirmar" | "separar" | "enviar" | "entregar" | "cancelar" | null;

const TEXTOS_ACAO: Record<
  Exclude<Acao, null>,
  { titulo: string; botao: string; rotulo: string }
> = {
  confirmar: {
    titulo: "Confirmar pagamento",
    botao: "Confirmar pagamento recebido",
    rotulo: "Observação (opcional — ex.: conferido no extrato)",
  },
  separar: {
    titulo: "Iniciar separação",
    botao: "Mover para “Em separação”",
    rotulo: "Observação (opcional)",
  },
  enviar: {
    titulo: "Marcar como enviado",
    botao: "Confirmar envio",
    rotulo: "Observação (opcional)",
  },
  entregar: {
    titulo: "Confirmar entrega",
    botao: "Confirmar que o cliente recebeu",
    rotulo: "Observação (opcional)",
  },
  cancelar: {
    titulo: "Cancelar pedido",
    botao: "Cancelar pedido",
    rotulo: "Motivo do cancelamento",
  },
};

const STATUS_DA_ACAO = {
  confirmar: "EM_SEPARACAO",
  separar: "EM_SEPARACAO",
  enviar: "ENVIADO",
  entregar: "ENTREGUE",
  cancelar: "CANCELADO",
} as const;

function documento(pedido: PedidoAdmin): string {
  const doc = pedido.cliente.documento;
  if (!doc) return "—";
  return pedido.cliente.tipo_pessoa === "PJ" ? formatarCnpj(doc) : formatarCpf(doc);
}

function Acoes({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: (p: PedidoAdmin) => void;
}) {
  const [acao, setAcao] = useState<Acao>(null);
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [enviando, setEnviando] = useState(false);
  const aguardando = pedido.status === "AGUARDANDO_PAGAMENTO";
  // Botões de teste só existem com o gateway SIMULADO (nunca em produção).
  const pagamentoSimulado = aguardando && pedido.simulacao_disponivel;

  const executar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const observacao = String(new FormData(evento.currentTarget).get("observacao") ?? "").trim();
    if (acao === "cancelar" && !observacao) {
      setMensagem({ tipo: "erro", texto: "Informe o motivo do cancelamento." });
      return;
    }
    if (acao === null) return;
    setEnviando(true);
    try {
      const texto = observacao || null;
      const atualizado =
        acao === "confirmar"
          ? await adminPedidos.confirmarPagamento(pedido.id, texto)
          : await adminPedidos.alterarStatus(pedido.id, STATUS_DA_ACAO[acao ?? "cancelar"], texto);
      aoAtualizar(atualizado);
      setMensagem({ tipo: "sucesso", texto: `Pedido agora está “${atualizado.status_nome}”.` });
      setAcao(null);
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };

  const simular = async (status: "APROVADO" | "RECUSADO") => {
    setEnviando(true);
    try {
      aoAtualizar(await adminPedidos.simularPagamento(pedido.id, status));
      setMensagem({ tipo: "sucesso", texto: `Aviso “${status}” do gateway simulado processado.` });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };

  const podeSeparar = pedido.proximos_status.includes("EM_SEPARACAO");
  const podeEnviar = pedido.proximos_status.includes("ENVIADO");
  const podeEntregar = pedido.proximos_status.includes("ENTREGUE");
  // RN-DEV-03: cancela enquanto não foi enviado (se pago, com estorno integral).
  const podeCancelar = pedido.pode_cancelar;
  const pago = !aguardando;
  if (!aguardando && !podeSeparar && !podeEnviar && !podeEntregar && !podeCancelar)
    return (
      <div className="space-y-3">
        {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
        <p className="text-slate-700">
          Nenhuma mudança de status disponível. Estornos e devoluções aparecem nas seções abaixo.
        </p>
      </div>
    );

  return (
    <div className="space-y-3">
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      {acao === null ? (
        <div className="flex flex-wrap gap-2">
          {aguardando && pedido.forma_pagamento !== "PIX" && (
            <Botao onClick={() => setAcao("confirmar")}>Confirmar pagamento</Botao>
          )}
          {podeSeparar && <Botao onClick={() => setAcao("separar")}>Iniciar separação</Botao>}
          {podeEnviar && <Botao onClick={() => setAcao("enviar")}>Marcar como enviado</Botao>}
          {podeEntregar && <Botao onClick={() => setAcao("entregar")}>Confirmar entrega</Botao>}
          {podeCancelar && (
            <Botao variante="fantasma" onClick={() => setAcao("cancelar")}>
              Cancelar pedido
            </Botao>
          )}
          {pagamentoSimulado && (
            <>
              <Botao
                variante="secundario"
                carregando={enviando}
                onClick={() => simular("APROVADO")}
              >
                Simular Pix aprovado
              </Botao>
              <Botao variante="fantasma" carregando={enviando} onClick={() => simular("RECUSADO")}>
                Simular Pix recusado
              </Botao>
            </>
          )}
        </div>
      ) : (
        <form onSubmit={executar} aria-label={TEXTOS_ACAO[acao].titulo} className="space-y-3">
          <h3 className="font-bold">{TEXTOS_ACAO[acao].titulo}</h3>
          {acao === "cancelar" && pago && (
            <p className="text-sm text-slate-700">
              O pedido já foi pago: o estoque volta para a venda e fica registrado um estorno
              integral de <strong>{formatarMoeda(pedido.total_centavos)}</strong>. Se o pagamento
              foi por Pix (chave) ou transferência, o cliente informa a chave Pix para receber.
            </p>
          )}
          {acao === "enviar" && (
            <p className="text-sm text-slate-700">
              Exige NF-e autorizada e código de rastreio (RN-PED-04). O cliente passa a ver o
              rastreio em “Meus pedidos”.
            </p>
          )}
          {acao === "entregar" && (
            <p className="text-sm text-slate-700">
              A data de hoje passa a contar os prazos de devolução do cliente (7 dias para
              arrependimento).
            </p>
          )}
          {acao === "confirmar" && (
            <p className="text-sm text-slate-700">
              Confira no extrato bancário se o valor de{" "}
              <strong>{formatarMoeda(pedido.total_centavos)}</strong> entrou. Ao confirmar, o
              estoque reservado é baixado definitivamente.
            </p>
          )}
          <div>
            <label htmlFor="observacao-acao" className="mb-1 block font-semibold">
              {TEXTOS_ACAO[acao].rotulo}
            </label>
            <input
              id="observacao-acao"
              name="observacao"
              maxLength={acao === "confirmar" ? 500 : 255}
              className={CLASSE_ENTRADA}
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <Botao
              type="submit"
              variante={acao === "cancelar" ? "perigo" : "primario"}
              carregando={enviando}
            >
              {TEXTOS_ACAO[acao].botao}
            </Botao>
            <Botao variante="fantasma" onClick={() => setAcao(null)}>
              Voltar
            </Botao>
          </div>
        </form>
      )}
    </div>
  );
}

function ObservacaoInterna({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: (p: PedidoAdmin) => void;
}) {
  const [texto, setTexto] = useState(pedido.observacao_interna ?? "");
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [salvando, setSalvando] = useState(false);

  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    setSalvando(true);
    try {
      aoAtualizar(await adminPedidos.salvarObservacao(pedido.id, texto.trim() || null));
      setMensagem({ tipo: "sucesso", texto: "Observação salva." });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form onSubmit={salvar} aria-label="Observação interna" className="space-y-2">
      {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
      <label htmlFor="observacao-interna" className="block font-semibold">
        Observação interna <span className="font-normal text-slate-600">(o cliente não vê)</span>
      </label>
      <textarea
        id="observacao-interna"
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        maxLength={1000}
        rows={3}
        className={CLASSE_ENTRADA}
      />
      <Botao type="submit" variante="fantasma" carregando={salvando}>
        Salvar observação
      </Botao>
    </form>
  );
}

/** RF-ADM-08..12: detalhe do pedido, pagamento, status, NF-e, envio, estornos e devoluções. */
export function PaginaPedidoAdmin() {
  const id = Number(useParams().id);
  const {
    dados: pedido,
    erro,
    carregando,
    definirDados,
  } = useCarregar((signal) => adminPedidos.obter(id, signal), [id]);
  useTituloPagina(pedido ? `Pedido ${pedido.numero}` : "Pedido");

  if (carregando && !pedido) return <Carregando />;
  if (erro) return <Alerta tipo="erro">{erro}</Alerta>;
  if (!pedido) return null;
  const pagamento = pedido.pagamento;

  return (
    <article aria-labelledby="titulo-pedido" className="space-y-6">
      <Link to="/admin/pedidos" className="font-semibold text-primaria-700 underline">
        ← Pedidos
      </Link>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1
            id="titulo-pedido"
            className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
          >
            Pedido {pedido.numero}
          </h1>
          <p className="text-slate-700">Feito em {formatarDataHora(pedido.criado_em)}</p>
        </div>
        <EtiquetaStatus status={pedido.status} />
      </header>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <section aria-labelledby="titulo-acoes" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-acoes" className="mb-3 text-lg font-semibold text-slate-900">
              Ações
            </h2>
            <div className="space-y-3">
              <AlertasPosVenda pedido={pedido} />
              <Acoes pedido={pedido} aoAtualizar={definirDados} />
            </div>
          </section>

          <SecaoNfe pedido={pedido} aoAtualizar={definirDados} />
          <SecaoEnvio pedido={pedido} aoAtualizar={definirDados} />
          <SecaoEstornos pedido={pedido} aoAtualizar={definirDados} />
          <SecaoDevolucoes pedido={pedido} aoAtualizar={definirDados} />

          <section
            aria-labelledby="titulo-pagamento"
            className="space-y-2 rounded-xl bg-white p-5 shadow-sm"
          >
            <h2 id="titulo-pagamento" className="text-lg font-semibold text-slate-900">
              Pagamento
            </h2>
            <p>
              {NOMES_FORMA_PAGAMENTO[pedido.forma_pagamento] ?? pedido.forma_pagamento}
              {pagamento && <> · {NOMES_STATUS_PAGAMENTO[pagamento.status]}</>}
            </p>
            {pedido.status === "AGUARDANDO_PAGAMENTO" && pedido.expira_em && (
              <p className="text-sm text-slate-700">
                Prazo para pagar: {formatarDataHora(pedido.expira_em)} (depois disso o pedido é
                cancelado e o estoque liberado).
              </p>
            )}
            {pagamento?.status === "EM_ANALISE" && (
              <p className="text-sm text-slate-700">
                Com comprovante em análise o prazo fica suspenso até você conferir.
              </p>
            )}
            {pagamento?.comprovante_enviado && (
              <p>
                Comprovante enviado em {formatarDataHora(pagamento.comprovante_enviado_em)} ·{" "}
                <a
                  href={adminPedidos.urlComprovante(pedido.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-semibold text-primaria-700 underline"
                >
                  Abrir comprovante<span className="sr-only"> (abre em nova aba)</span>
                </a>
              </p>
            )}
            {pagamento?.aprovado_em && <p>Aprovado em {formatarDataHora(pagamento.aprovado_em)}</p>}
            {pedido.motivo_cancelamento && (
              <p>Motivo do cancelamento: {pedido.motivo_cancelamento}</p>
            )}
          </section>

          <section aria-labelledby="titulo-itens" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-itens" className="mb-3 text-lg font-semibold text-slate-900">
              Itens
            </h2>
            <ItensPedido pedido={pedido} />
          </section>

          <section aria-labelledby="titulo-obs" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-obs" className="sr-only">
              Observação interna
            </h2>
            <ObservacaoInterna pedido={pedido} aoAtualizar={definirDados} />
          </section>
        </div>

        <aside className="h-fit space-y-6">
          <section aria-labelledby="titulo-cliente" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-cliente" className="mb-2 text-lg font-semibold text-slate-900">
              Cliente
            </h2>
            <p>
              <Link
                to={`/admin/clientes/${pedido.cliente.id}`}
                className="font-semibold text-primaria-700 underline"
              >
                {pedido.cliente.nome}
              </Link>
            </p>
            <p className="text-sm">
              {pedido.cliente.tipo_pessoa === "PJ" ? "CNPJ" : "CPF"}: {documento(pedido)}
            </p>
            <p className="text-sm break-all">{pedido.cliente.email}</p>
            <p className="text-sm">{formatarTelefone(pedido.cliente.telefone)}</p>
          </section>
          <section aria-labelledby="titulo-entrega" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-entrega" className="mb-2 text-lg font-semibold text-slate-900">
              Entrega
            </h2>
            <EnderecoEntrega pedido={pedido} />
          </section>
          <section aria-labelledby="titulo-valores" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-valores" className="mb-2 text-lg font-semibold text-slate-900">
              Valores
            </h2>
            <ValoresPedido pedido={pedido} />
          </section>
          <section aria-labelledby="titulo-historico" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-historico" className="mb-3 text-lg font-semibold text-slate-900">
              Histórico
            </h2>
            <LinhaDoTempo historico={pedido.historico} />
          </section>
        </aside>
      </div>
    </article>
  );
}
