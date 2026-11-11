import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useParams } from "react-router";

import {
  BotaoCopiar,
  EnderecoEntrega,
  EtiquetaStatus,
  ItensPedido,
  LinhaDoTempo,
  ValoresPedido,
} from "../../componentes/pedidos/ComponentesPedido";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { NOMES_FORMA_PAGAMENTO, NOMES_STATUS_PAGAMENTO, pedidosApi } from "../../servicos/pedidos";
import type { Pedido } from "../../servicos/pedidos";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;
const TAMANHO_MAXIMO_COMPROVANTE = 5 * 1024 * 1024;
const INTERVALO_CONSULTA_PIX_MS = 10_000;

function InstrucoesPagamento({ pedido }: { pedido: Pedido }) {
  const pagamento = pedido.pagamento;
  const instrucoes = pagamento?.instrucoes;
  if (!pagamento || !instrucoes || pedido.status !== "AGUARDANDO_PAGAMENTO") return null;
  return (
    <div className="space-y-3">
      <p>
        Valor a pagar:{" "}
        <strong className="text-lg">{formatarMoeda(pagamento.valor_centavos)}</strong>
        {pedido.expira_em && (
          <>
            {" "}
            · pague até <strong>{formatarDataHora(pedido.expira_em)}</strong>
          </>
        )}
      </p>
      {instrucoes.pix_chave && (
        <div className="rounded-lg bg-slate-50 p-3">
          <p className="text-sm text-slate-700">Chave Pix</p>
          <p className="font-mono text-lg break-all">{instrucoes.pix_chave}</p>
          {instrucoes.pix_titular && (
            <p className="text-sm text-slate-700">Titular: {instrucoes.pix_titular}</p>
          )}
          <div className="mt-2">
            <BotaoCopiar texto={instrucoes.pix_chave} rotulo="Copiar chave Pix" />
          </div>
        </div>
      )}
      {instrucoes.transferencia && (
        <div className="rounded-lg bg-slate-50 p-3">
          <p className="text-sm text-slate-700">Dados para transferência</p>
          <p className="whitespace-pre-line">{instrucoes.transferencia}</p>
        </div>
      )}
      {instrucoes.pix_copia_e_cola && (
        <div className="rounded-lg bg-slate-50 p-3">
          <p className="text-sm text-slate-700">Pix copia e cola</p>
          <p className="font-mono text-sm break-all">{instrucoes.pix_copia_e_cola}</p>
          <div className="mt-2">
            <BotaoCopiar texto={instrucoes.pix_copia_e_cola} rotulo="Copiar código Pix" />
          </div>
          <p className="mt-2 text-sm text-slate-700">
            A confirmação é automática: esta página mostra “Pago” assim que o banco avisar.
          </p>
        </div>
      )}
    </div>
  );
}

function EnvioComprovante({
  pedido,
  aoAtualizar,
}: {
  pedido: Pedido;
  aoAtualizar: (p: Pedido) => void;
}) {
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [enviando, setEnviando] = useState(false);
  const entrada = useRef<HTMLInputElement>(null);

  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const arquivo = entrada.current?.files?.[0];
    if (!arquivo) {
      setMensagem({ tipo: "erro", texto: "Escolha o arquivo do comprovante." });
      return;
    }
    if (arquivo.size > TAMANHO_MAXIMO_COMPROVANTE) {
      setMensagem({ tipo: "erro", texto: "O comprovante deve ter no máximo 5 MB." });
      return;
    }
    setEnviando(true);
    try {
      aoAtualizar(await pedidosApi.enviarComprovante(pedido.numero, arquivo));
      setMensagem({
        tipo: "sucesso",
        texto:
          "Comprovante enviado! Vamos conferir e avisar você assim que o pagamento for confirmado.",
      });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };

  return (
    <form onSubmit={enviar} aria-label="Enviar comprovante" className="space-y-3" noValidate>
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <div>
        <label htmlFor="comprovante" className="block font-semibold">
          {pedido.pagamento?.comprovante_enviado
            ? "Enviar outro comprovante"
            : "Já pagou? Envie o comprovante"}
        </label>
        <p id="dica-comprovante" className="text-sm text-slate-700">
          PDF, JPG, PNG ou WebP, até 5 MB.
        </p>
        <input
          ref={entrada}
          id="comprovante"
          type="file"
          accept="application/pdf,image/jpeg,image/png,image/webp"
          aria-describedby="dica-comprovante"
          className="mt-1 block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-primaria-50 file:px-4 file:py-2 file:font-semibold file:text-primaria-700"
        />
      </div>
      <Botao type="submit" carregando={enviando}>
        Enviar comprovante
      </Botao>
    </form>
  );
}

function CancelarPedido({
  pedido,
  aoAtualizar,
}: {
  pedido: Pedido;
  aoAtualizar: (p: Pedido) => void;
}) {
  const [confirmando, setConfirmando] = useState(false);
  const [cancelando, setCancelando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const cancelar = async () => {
    setCancelando(true);
    try {
      aoAtualizar(await pedidosApi.cancelar(pedido.numero));
    } catch (falha) {
      setErro(mensagemErro(falha));
      setCancelando(false);
    }
  };

  if (!confirmando)
    return (
      <Botao variante="fantasma" onClick={() => setConfirmando(true)}>
        Cancelar pedido
      </Botao>
    );
  return (
    <div className="space-y-3 rounded-lg border border-perigo-700 p-3">
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      <p className="font-semibold">Tem certeza que deseja cancelar o pedido {pedido.numero}?</p>
      <div className="flex flex-wrap gap-2">
        <Botao variante="perigo" carregando={cancelando} onClick={cancelar}>
          Sim, cancelar pedido
        </Botao>
        <Botao variante="fantasma" onClick={() => setConfirmando(false)}>
          Voltar
        </Botao>
      </div>
    </div>
  );
}

export function PaginaPedidoCliente() {
  const { numero = "" } = useParams();
  useTituloPagina(`Pedido ${numero}`);
  const local = useLocation();
  const pedidoCriado = (local.state as { pedidoCriado?: boolean } | null)?.pedidoCriado;
  const {
    dados: pedido,
    erro,
    carregando,
    definirDados,
  } = useCarregar((signal) => pedidosApi.obter(numero, signal), [numero]);

  // Pix automático: consulta o status de tempos em tempos até o pagamento ser confirmado.
  const aguardandoPix =
    pedido?.forma_pagamento === "PIX" && pedido.status === "AGUARDANDO_PAGAMENTO";
  useEffect(() => {
    if (!aguardandoPix) return;
    const temporizador = window.setInterval(() => {
      pedidosApi
        .obter(numero)
        .then(definirDados)
        .catch(() => undefined); // falha momentânea: tenta de novo no próximo ciclo
    }, INTERVALO_CONSULTA_PIX_MS);
    return () => window.clearInterval(temporizador);
  }, [aguardandoPix, numero, definirDados]);

  if (carregando && !pedido) return <Carregando />;
  if (erro) return <Alerta tipo="erro">{erro}</Alerta>;
  if (!pedido) return null;
  const pagamento = pedido.pagamento;

  return (
    <article aria-labelledby="titulo-pedido" className="space-y-6">
      <Link to="/minha-conta/pedidos" className="font-semibold text-primaria-700 underline">
        ← Meus pedidos
      </Link>
      {pedidoCriado && (
        <Alerta tipo="sucesso">
          <strong>Pedido realizado!</strong> Siga as instruções abaixo para pagar.
        </Alerta>
      )}
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="titulo-pedido" className="text-2xl font-bold text-primaria-900">
            Pedido {pedido.numero}
          </h2>
          <p className="text-slate-700">Feito em {formatarDataHora(pedido.criado_em)}</p>
        </div>
        <EtiquetaStatus status={pedido.status} />
      </header>

      {pedido.status === "CANCELADO" && pedido.motivo_cancelamento && (
        <Alerta tipo="info">Motivo do cancelamento: {pedido.motivo_cancelamento}</Alerta>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section
            aria-labelledby="titulo-pagamento"
            className="space-y-3 rounded-xl bg-white p-4 shadow-sm"
          >
            <h3 id="titulo-pagamento" className="text-xl font-bold text-primaria-900">
              Pagamento
            </h3>
            <p>
              {NOMES_FORMA_PAGAMENTO[pedido.forma_pagamento] ?? pedido.forma_pagamento}
              {pagamento && <> · {NOMES_STATUS_PAGAMENTO[pagamento.status]}</>}
            </p>
            {pagamento?.status === "EM_ANALISE" && (
              <Alerta tipo="info">
                Recebemos seu comprovante em {formatarDataHora(pagamento.comprovante_enviado_em)}.
                Assim que a loja conferir, o pedido muda para “Pago”.
              </Alerta>
            )}
            <InstrucoesPagamento pedido={pedido} />
            {pedido.pode_enviar_comprovante && (
              <EnvioComprovante pedido={pedido} aoAtualizar={definirDados} />
            )}
            {pedido.pode_cancelar && <CancelarPedido pedido={pedido} aoAtualizar={definirDados} />}
          </section>

          <section aria-labelledby="titulo-itens" className="rounded-xl bg-white p-4 shadow-sm">
            <h3 id="titulo-itens" className="mb-3 text-xl font-bold text-primaria-900">
              Itens
            </h3>
            <ItensPedido pedido={pedido} />
          </section>

          <section aria-labelledby="titulo-entrega" className="rounded-xl bg-white p-4 shadow-sm">
            <h3 id="titulo-entrega" className="mb-3 text-xl font-bold text-primaria-900">
              Entrega
            </h3>
            <EnderecoEntrega pedido={pedido} />
          </section>
        </div>

        <aside className="h-fit space-y-6">
          <section aria-labelledby="titulo-valores" className="rounded-xl bg-white p-4 shadow-sm">
            <h3 id="titulo-valores" className="mb-2 text-xl font-bold text-primaria-900">
              Valores
            </h3>
            <ValoresPedido pedido={pedido} />
          </section>
          <section aria-labelledby="titulo-historico" className="rounded-xl bg-white p-4 shadow-sm">
            <h3 id="titulo-historico" className="mb-3 text-xl font-bold text-primaria-900">
              Acompanhamento
            </h3>
            <LinhaDoTempo historico={pedido.historico} />
          </section>
        </aside>
      </div>
    </article>
  );
}
