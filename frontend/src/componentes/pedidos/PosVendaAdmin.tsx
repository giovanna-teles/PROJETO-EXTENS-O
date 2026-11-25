import { useId, useState } from "react";
import type { ComponentProps, FormEvent, ReactNode } from "react";

import { CLASSE_ENTRADA, Campo } from "../formulario/Campo";
import { CampoSelecao } from "../formulario/CampoSelecao";
import { Alerta } from "../ui/Alerta";
import { Botao } from "../ui/Botao";
import type { PedidoAdmin } from "../../servicos/pedidos";
import { NOMES_STATUS_ENVIO, NOMES_TIPO_DEVOLUCAO, adminPosVenda } from "../../servicos/posvenda";
import type { DevolucaoAdmin, EstornoAdmin, NotaFiscalAdmin } from "../../servicos/posvenda";
import { centavosParaReais, reaisParaCentavos } from "../../utilitarios/dinheiro";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarData, formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";
import { BotaoCopiar } from "./ComponentesPedido";

type AoAtualizar = (pedido: PedidoAdmin) => void;
type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;
const CLASSE_LINK = "font-semibold text-primaria-700 underline";
const CLASSE_ARQUIVO =
  "mt-1 block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-primaria-50 " +
  "file:px-4 file:py-2 file:font-semibold file:text-primaria-700";

/** Executa uma ação da API e mostra o resultado (sucesso ou erro) de forma acessível. */
function useAcao(aoAtualizar: AoAtualizar) {
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [enviando, setEnviando] = useState(false);
  const executar = async (acao: () => Promise<PedidoAdmin>, sucesso: string) => {
    setEnviando(true);
    try {
      aoAtualizar(await acao());
      setMensagem({ tipo: "sucesso", texto: sucesso });
      return true;
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
      return false;
    } finally {
      setEnviando(false);
    }
  };
  const avisar = (texto: string) => setMensagem({ tipo: "erro", texto });
  const aviso = mensagem && (
    <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
      {mensagem.texto}
    </Alerta>
  );
  return { executar, enviando, aviso, avisar };
}

function AreaTexto({
  rotulo,
  dica,
  ...props
}: { rotulo: string; dica?: string } & ComponentProps<"textarea">) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block font-semibold text-slate-800">
        {rotulo}
        {props.required && (
          <span className="text-perigo-700" aria-hidden="true">
            {" "}
            *
          </span>
        )}
      </label>
      <textarea
        id={id}
        rows={3}
        aria-describedby={dica ? `${id}-dica` : undefined}
        className={CLASSE_ENTRADA}
        {...props}
      />
      {dica && (
        <p id={`${id}-dica`} className="mt-1 text-sm text-slate-600">
          {dica}
        </p>
      )}
    </div>
  );
}

function Secao({ id, titulo, children }: { id: string; titulo: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="space-y-3 rounded-xl bg-white p-5 shadow-sm">
      <h2 id={id} className="text-lg font-semibold text-slate-900">
        {titulo}
      </h2>
      {children}
    </section>
  );
}

export function AlertasPosVenda({ pedido }: { pedido: PedidoAdmin }) {
  const alertas = pedido.posvenda_admin.alertas;
  if (alertas.length === 0) return null;
  return (
    <div className="space-y-2">
      {alertas.map((texto) => (
        <Alerta key={texto} tipo="aviso">
          {texto}
        </Alerta>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------------- NF-e

function CancelarNota({
  pedido,
  nota,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  nota: NotaFiscalAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const [aberto, setAberto] = useState(false);
  const [justificativa, setJustificativa] = useState("");
  const { executar, enviando, aviso } = useAcao(aoAtualizar);
  if (!aberto)
    return (
      <div className="space-y-2">
        {aviso}
        <Botao variante="fantasma" onClick={() => setAberto(true)}>
          Cancelar NF-e nº {nota.numero}
        </Botao>
      </div>
    );
  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    if (
      await executar(
        () => adminPosVenda.cancelarNfe(pedido.id, nota.id, justificativa.trim()),
        `NF-e nº ${nota.numero} cancelada.`,
      )
    )
      setAberto(false);
  };
  return (
    <form onSubmit={enviar} aria-label="Cancelar NF-e" className="space-y-2">
      {aviso}
      <AreaTexto
        rotulo="Justificativa do cancelamento"
        dica="Exigência da SEFAZ: de 15 a 255 caracteres."
        required
        minLength={15}
        maxLength={255}
        value={justificativa}
        onChange={(e) => setJustificativa(e.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        <Botao type="submit" variante="perigo" carregando={enviando}>
          Confirmar cancelamento da NF-e
        </Botao>
        <Botao variante="fantasma" onClick={() => setAberto(false)}>
          Voltar
        </Botao>
      </div>
    </form>
  );
}

function AnexarNota({ pedido, aoAtualizar }: { pedido: PedidoAdmin; aoAtualizar: AoAtualizar }) {
  const acoes = pedido.posvenda_admin.acoes;
  const [aberto, setAberto] = useState(false);
  const { executar, enviando, aviso, avisar } = useAcao(aoAtualizar);
  const opcoes = [
    ...(acoes.pode_anexar_nfe_venda ? [{ valor: "SAIDA", texto: "NF-e de venda" }] : []),
    ...(acoes.pode_anexar_nfe_devolucao
      ? [{ valor: "DEVOLUCAO", texto: "NF-e de devolução (entrada)" }]
      : []),
  ];
  if (opcoes.length === 0) return null;
  if (!aberto)
    return (
      <div className="space-y-2">
        {aviso}
        <Botao variante="fantasma" onClick={() => setAberto(true)}>
          Anexar XML de NF-e emitida fora
        </Botao>
      </div>
    );
  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const dados = new FormData(evento.currentTarget);
    const xml = dados.get("xml");
    const danfe = dados.get("danfe");
    if (!(xml instanceof File) || xml.size === 0) {
      avisar("Escolha o arquivo XML da NF-e autorizada.");
      return;
    }
    const tipo = String(dados.get("tipo")) as "SAIDA" | "DEVOLUCAO";
    if (
      await executar(
        () =>
          adminPosVenda.anexarNfe(
            pedido.id,
            tipo,
            xml,
            danfe instanceof File && danfe.size > 0 ? danfe : null,
          ),
        "NF-e registrada.",
      )
    )
      setAberto(false);
  };
  return (
    <form onSubmit={enviar} aria-label="Anexar NF-e" className="space-y-3" noValidate>
      {aviso}
      <CampoSelecao rotulo="Tipo de nota" name="tipo" opcoes={opcoes} />
      <div>
        <label htmlFor="nfe-xml" className="block font-semibold">
          XML da NF-e autorizada{" "}
          <span className="text-perigo-700" aria-hidden="true">
            *
          </span>
        </label>
        <input
          id="nfe-xml"
          name="xml"
          type="file"
          accept=".xml,application/xml,text/xml"
          className={CLASSE_ARQUIVO}
        />
      </div>
      <div>
        <label htmlFor="nfe-danfe" className="block font-semibold">
          DANFE em PDF (opcional)
        </label>
        <input
          id="nfe-danfe"
          name="danfe"
          type="file"
          accept="application/pdf"
          className={CLASSE_ARQUIVO}
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Botao type="submit" carregando={enviando}>
          Registrar NF-e
        </Botao>
        <Botao variante="fantasma" onClick={() => setAberto(false)}>
          Voltar
        </Botao>
      </div>
    </form>
  );
}

export function SecaoNfe({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const { notas_fiscais: notas, acoes } = pedido.posvenda_admin;
  const { executar, enviando, aviso } = useAcao(aoAtualizar);
  const mercadoriaSaiu = ["ENVIADO", "ENTREGUE", "DEVOLVIDO"].includes(pedido.status);
  const mostrar = notas.length > 0 || acoes.pode_anexar_nfe_venda || acoes.pode_emitir_nfe;
  if (!mostrar) return null;
  return (
    <Secao id="titulo-nfe" titulo="Nota fiscal (NF-e)">
      {aviso}
      {notas.length === 0 && <p className="text-slate-700">Nenhuma NF-e registrada.</p>}
      <ul className="space-y-3">
        {notas.map((nota) => {
          const cancelavel =
            nota.cancelavel_ate !== null &&
            !mercadoriaSaiu &&
            new Date(nota.cancelavel_ate).getTime() > Date.now();
          return (
            <li key={nota.id} className="space-y-1 rounded-lg bg-slate-50 p-3">
              <p className="font-semibold">
                NF-e {nota.tipo === "SAIDA" ? "de venda" : "de devolução"} nº {nota.numero} · série{" "}
                {nota.serie} ·{" "}
                {nota.status === "AUTORIZADA"
                  ? "Autorizada"
                  : nota.status === "CANCELADA"
                    ? "Cancelada"
                    : nota.status}
                {nota.provedor === "SIMULADO" && " · SIMULADA (sem valor fiscal)"}
                {nota.provedor === "MANUAL" && " · emitida fora do sistema"}
              </p>
              {nota.chave_acesso && (
                <p className="font-mono text-sm break-all">Chave: {nota.chave_acesso}</p>
              )}
              {nota.mensagem && <p className="text-sm text-slate-700">{nota.mensagem}</p>}
              {nota.justificativa_cancelamento && (
                <p className="text-sm">Cancelada: {nota.justificativa_cancelamento}</p>
              )}
              <p className="flex flex-wrap gap-4">
                {nota.tem_danfe && (
                  <a
                    href={adminPosVenda.urlNota(pedido.id, nota.id, "danfe")}
                    className={CLASSE_LINK}
                  >
                    DANFE (PDF)
                  </a>
                )}
                {nota.tem_xml && (
                  <a
                    href={adminPosVenda.urlNota(pedido.id, nota.id, "xml")}
                    className={CLASSE_LINK}
                  >
                    XML
                  </a>
                )}
              </p>
              {cancelavel && (
                <>
                  <p className="text-sm text-slate-700">
                    Pode ser cancelada até {formatarDataHora(nota.cancelavel_ate)}.
                  </p>
                  <CancelarNota pedido={pedido} nota={nota} aoAtualizar={aoAtualizar} />
                </>
              )}
            </li>
          );
        })}
      </ul>
      <div className="flex flex-wrap gap-2">
        {acoes.pode_emitir_nfe && (
          <Botao
            carregando={enviando}
            onClick={() => executar(() => adminPosVenda.emitirNfe(pedido.id), "NF-e emitida.")}
          >
            Emitir NF-e{acoes.emissor_nfe === "SIMULADO" ? " (simulada)" : ""}
          </Botao>
        )}
      </div>
      {!acoes.emissor_nfe && acoes.pode_anexar_nfe_venda && (
        <p className="text-sm text-slate-700">
          Nenhum emissor de NF-e configurado (pendência P-07): emita a nota no emissor da SEFAZ ou
          com o contador e anexe o XML aqui.
        </p>
      )}
      <AnexarNota pedido={pedido} aoAtualizar={aoAtualizar} />
    </Secao>
  );
}

// ---------------------------------------------------------------------------------- envio

function InformarRastreio({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const envio = pedido.posvenda_admin.envio;
  const [aberto, setAberto] = useState(false);
  const { executar, enviando, aviso, avisar } = useAcao(aoAtualizar);
  if (!aberto)
    return (
      <div className="space-y-2">
        {aviso}
        <Botao variante="fantasma" onClick={() => setAberto(true)}>
          {envio ? "Corrigir rastreio" : "Informar código de rastreio"}
        </Botao>
      </div>
    );
  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const dados = new FormData(evento.currentTarget);
    const texto = (nome: string) => String(dados.get(nome) ?? "").trim();
    const custoTexto = texto("custo");
    const custo = custoTexto ? reaisParaCentavos(custoTexto) : null;
    if (custoTexto && custo === null) {
      avisar("Custo da etiqueta inválido. Use o formato 12,34.");
      return;
    }
    if (
      await executar(
        () =>
          adminPosVenda.informarRastreio(pedido.id, {
            transportadora: texto("transportadora"),
            servico: texto("servico"),
            codigo_rastreio: texto("codigo"),
            url_rastreio: texto("url") || null,
            custo_real_centavos: custo,
          }),
        "Rastreio salvo.",
      )
    )
      setAberto(false);
  };
  return (
    <form onSubmit={enviar} aria-label="Informar rastreio" className="grid gap-3 sm:grid-cols-2">
      <div className="sm:col-span-2">{aviso}</div>
      <Campo
        rotulo="Transportadora"
        name="transportadora"
        obrigatorio
        required
        defaultValue={envio?.transportadora ?? pedido.frete_transportadora}
      />
      <Campo
        rotulo="Serviço"
        name="servico"
        obrigatorio
        required
        defaultValue={envio?.servico ?? pedido.frete_servico}
      />
      <Campo
        rotulo="Código de rastreio"
        name="codigo"
        obrigatorio
        required
        defaultValue={envio?.codigo_rastreio ?? ""}
      />
      <Campo
        rotulo="Custo da etiqueta (R$)"
        name="custo"
        inputMode="decimal"
        dica="Opcional — para comparar com o frete cobrado."
        defaultValue={centavosParaReais(envio?.custo_real_centavos)}
      />
      <Campo
        rotulo="Link de rastreio (opcional)"
        name="url"
        type="url"
        className="sm:col-span-2"
        dica="Começando com https://"
        defaultValue={envio?.url_rastreio ?? ""}
      />
      <div className="flex flex-wrap gap-2 sm:col-span-2">
        <Botao type="submit" carregando={enviando}>
          Salvar rastreio
        </Botao>
        <Botao variante="fantasma" onClick={() => setAberto(false)}>
          Voltar
        </Botao>
      </div>
    </form>
  );
}

export function SecaoEnvio({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const { envio, acoes } = pedido.posvenda_admin;
  const { executar, enviando, aviso } = useAcao(aoAtualizar);
  const mostrar = envio || acoes.pode_informar_rastreio || pedido.status === "EM_SEPARACAO";
  if (!mostrar) return null;
  const precisaNfe =
    pedido.status === "EM_SEPARACAO" &&
    !pedido.posvenda_admin.notas_fiscais.some(
      (n) => n.tipo === "SAIDA" && n.status === "AUTORIZADA",
    );
  return (
    <Secao id="titulo-envio" titulo="Envio">
      {aviso}
      {envio ? (
        <div className="space-y-1">
          <p>
            {envio.transportadora} {envio.servico} ·{" "}
            <strong>{NOMES_STATUS_ENVIO[envio.status]}</strong>
            {envio.provedor === "SIMULADO" && " · etiqueta SIMULADA"}
          </p>
          {envio.codigo_rastreio && (
            <p className="flex flex-wrap items-center gap-2">
              Rastreio: <span className="font-mono font-semibold">{envio.codigo_rastreio}</span>
              <BotaoCopiar texto={envio.codigo_rastreio} rotulo="Copiar código" />
            </p>
          )}
          {envio.custo_real_centavos !== null && (
            <p className="text-sm">
              Custo da etiqueta: {formatarMoeda(envio.custo_real_centavos)} · frete cobrado:{" "}
              {formatarMoeda(pedido.frete_centavos)}
            </p>
          )}
          <p className="flex flex-wrap gap-4">
            {envio.tem_etiqueta && (
              <a href={adminPosVenda.urlEtiqueta(pedido.id)} className={CLASSE_LINK}>
                Baixar etiqueta (PDF)
              </a>
            )}
            {envio.etiqueta_url && (
              <a
                href={envio.etiqueta_url}
                target="_blank"
                rel="noopener noreferrer"
                className={CLASSE_LINK}
              >
                Imprimir etiqueta no Melhor Envio
                <span className="sr-only"> (abre em nova aba)</span>
              </a>
            )}
          </p>
          {envio.eventos_rastreio.length > 0 && (
            <ul className="list-disc pl-5 text-sm">
              {envio.eventos_rastreio.map((e, i) => (
                <li key={i}>
                  {e.data ? `${formatarDataHora(e.data)} — ` : ""}
                  {e.descricao}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <p className="text-slate-700">
          {precisaNfe
            ? "Emita ou anexe a NF-e antes de gerar a etiqueta e enviar (RN-FRE-04)."
            : "Nenhum envio registrado."}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {acoes.pode_gerar_etiqueta && (
          <Botao
            carregando={enviando}
            onClick={() =>
              executar(() => adminPosVenda.gerarEtiqueta(pedido.id), "Etiqueta gerada.")
            }
          >
            Gerar etiqueta
            {acoes.emissor_etiquetas === "SIMULADO" ? " (simulada)" : " no Melhor Envio"}
          </Botao>
        )}
        {acoes.pode_atualizar_rastreio && (
          <Botao
            variante="fantasma"
            carregando={enviando}
            onClick={() =>
              executar(() => adminPosVenda.atualizarRastreio(pedido.id), "Rastreio atualizado.")
            }
          >
            Atualizar rastreio
          </Botao>
        )}
      </div>
      {acoes.pode_informar_rastreio && (
        <InformarRastreio pedido={pedido} aoAtualizar={aoAtualizar} />
      )}
    </Secao>
  );
}

// -------------------------------------------------------------------------------- estornos

function CartaoEstorno({
  pedido,
  estorno,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  estorno: EstornoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const { executar, enviando, aviso, avisar } = useAcao(aoAtualizar);
  const idArquivo = useId();
  const concluir = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const arquivo = new FormData(evento.currentTarget).get("comprovante");
    const comprovante = arquivo instanceof File && arquivo.size > 0 ? arquivo : null;
    if (estorno.metodo === "PIX_MANUAL" && !comprovante) {
      avisar("Anexe o comprovante do Pix feito ao cliente.");
      return;
    }
    await executar(
      () => adminPosVenda.concluirEstorno(pedido.id, estorno.id, comprovante),
      "Estorno registrado.",
    );
  };
  return (
    <li className="space-y-2 rounded-lg bg-slate-50 p-3">
      <p className="font-semibold">
        {formatarMoeda(estorno.valor_centavos)} · {estorno.motivo} ·{" "}
        {estorno.status === "CONCLUIDO"
          ? `Concluído em ${formatarDataHora(estorno.concluido_em)}`
          : "Pendente"}
      </p>
      {estorno.metodo === "PIX_MANUAL" && estorno.chave_pix && (
        <p className="flex flex-wrap items-center gap-2">
          Chave Pix do cliente: <span className="font-mono">{estorno.chave_pix}</span>
          <BotaoCopiar texto={estorno.chave_pix} rotulo="Copiar chave" />
        </p>
      )}
      {estorno.aguardando_chave_pix && (
        <p className="text-sm text-slate-700">
          Aguardando o cliente informar a chave Pix em “Meus pedidos”.
        </p>
      )}
      {estorno.tem_comprovante && (
        <a
          href={adminPosVenda.urlComprovanteEstorno(pedido.id, estorno.id)}
          className={CLASSE_LINK}
        >
          Comprovante do estorno
        </a>
      )}
      {aviso}
      {estorno.status === "PENDENTE" && (
        <form
          onSubmit={concluir}
          aria-label={`Concluir estorno ${estorno.id}`}
          className="space-y-2"
          noValidate
        >
          {estorno.metodo === "PIX_MANUAL" ? (
            <div>
              <label htmlFor={idArquivo} className="block font-semibold">
                Comprovante do Pix feito ao cliente
              </label>
              <input
                id={idArquivo}
                name="comprovante"
                type="file"
                accept="application/pdf,image/jpeg,image/png,image/webp"
                className={CLASSE_ARQUIVO}
              />
            </div>
          ) : (
            <p className="text-sm text-slate-700">
              O valor será devolvido pelo gateway de pagamento.
            </p>
          )}
          <Botao type="submit" carregando={enviando}>
            {estorno.metodo === "PIX_MANUAL" ? "Registrar estorno feito" : "Estornar pelo gateway"}
          </Botao>
        </form>
      )}
    </li>
  );
}

export function SecaoEstornos({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const estornos = pedido.posvenda_admin.estornos;
  if (estornos.length === 0) return null;
  return (
    <Secao id="titulo-estornos" titulo="Estornos">
      <ul className="space-y-3">
        {estornos.map((e) => (
          <CartaoEstorno key={e.id} pedido={pedido} estorno={e} aoAtualizar={aoAtualizar} />
        ))}
      </ul>
    </Secao>
  );
}

// ------------------------------------------------------------------------------ devoluções

function AcoesDevolucao({
  pedido,
  devolucao,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  devolucao: DevolucaoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const [modo, setModo] = useState<"aprovar" | "recusar" | "receber" | null>(null);
  const { executar, enviando, aviso, avisar } = useAcao(aoAtualizar);
  const podeAprovar = devolucao.status === "SOLICITADA";
  const podeReceber = devolucao.status === "APROVADA";
  if (!podeAprovar && !podeReceber) return aviso || null;

  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const dados = new FormData(evento.currentTarget);
    const texto = (nome: string) => String(dados.get(nome) ?? "").trim();
    let ok = false;
    if (modo === "aprovar") {
      const valor = reaisParaCentavos(texto("valor"));
      if (valor === null || valor <= 0) {
        avisar("Valor do estorno inválido. Use o formato 123,45.");
        return;
      }
      ok = await executar(
        () => adminPosVenda.aprovarDevolucao(pedido.id, devolucao.id, texto("instrucoes"), valor),
        "Devolução aprovada. O cliente já vê as instruções de envio.",
      );
    } else if (modo === "recusar") {
      ok = await executar(
        () => adminPosVenda.recusarDevolucao(pedido.id, devolucao.id, texto("justificativa")),
        "Devolução recusada.",
      );
    } else if (modo === "receber") {
      const itens = devolucao.itens.map((item) => ({
        item_id: item.id,
        destino: texto(`destino-${item.id}`) as "VENDAVEL" | "AVARIADO",
      }));
      ok = await executar(
        () => adminPosVenda.receberDevolucao(pedido.id, devolucao.id, itens),
        "Recebimento registrado. Faça o estorno abaixo.",
      );
    }
    if (ok) setModo(null);
  };

  return (
    <div className="space-y-2">
      {aviso}
      {modo === null && (
        <div className="flex flex-wrap gap-2">
          {podeAprovar && <Botao onClick={() => setModo("aprovar")}>Aprovar devolução</Botao>}
          {podeReceber && (
            <Botao onClick={() => setModo("receber")}>Registrar recebimento do produto</Botao>
          )}
          <Botao variante="fantasma" onClick={() => setModo("recusar")}>
            Recusar devolução
          </Botao>
        </div>
      )}
      {modo !== null && (
        <form onSubmit={enviar} aria-label={`Devolução ${devolucao.id}`} className="space-y-3">
          {modo === "aprovar" && (
            <>
              <AreaTexto
                rotulo="Instruções para o cliente enviar o produto"
                name="instrucoes"
                required
                minLength={10}
                maxLength={2000}
                rows={4}
                dica="Ex.: código de postagem reversa, endereço, prazo. O frete de retorno é por conta da loja."
              />
              <Campo
                rotulo="Valor do estorno (R$)"
                name="valor"
                obrigatorio
                inputMode="decimal"
                defaultValue={centavosParaReais(devolucao.valor_sugerido_centavos)}
                dica="Sugerido: parte paga pelos itens; na devolução total, inclui o frete de ida."
                className="max-w-xs"
              />
            </>
          )}
          {modo === "recusar" && (
            <AreaTexto
              rotulo="Justificativa da recusa (o cliente vê)"
              name="justificativa"
              required
              minLength={10}
              maxLength={500}
            />
          )}
          {modo === "receber" &&
            devolucao.itens.map((item) => (
              <CampoSelecao
                key={item.id}
                rotulo={`${item.quantidade} × ${item.nome}`}
                name={`destino-${item.id}`}
                opcoes={[
                  { valor: "VENDAVEL", texto: "Em bom estado — volta ao estoque" },
                  { valor: "AVARIADO", texto: "Avariado — registrar como perda" },
                ]}
              />
            ))}
          <div className="flex flex-wrap gap-2">
            <Botao
              type="submit"
              variante={modo === "recusar" ? "perigo" : "primario"}
              carregando={enviando}
            >
              {modo === "aprovar"
                ? "Aprovar"
                : modo === "recusar"
                  ? "Recusar"
                  : "Confirmar recebimento"}
            </Botao>
            <Botao variante="fantasma" onClick={() => setModo(null)}>
              Voltar
            </Botao>
          </div>
        </form>
      )}
    </div>
  );
}

export function SecaoDevolucoes({
  pedido,
  aoAtualizar,
}: {
  pedido: PedidoAdmin;
  aoAtualizar: AoAtualizar;
}) {
  const devolucoes = pedido.posvenda_admin.devolucoes;
  if (devolucoes.length === 0) return null;
  return (
    <Secao id="titulo-devolucoes" titulo="Devoluções">
      <ul className="space-y-3">
        {devolucoes.map((d) => (
          <li key={d.id} className="space-y-2 rounded-lg bg-slate-50 p-3">
            <p className="font-semibold">
              Nº {d.id} · {NOMES_TIPO_DEVOLUCAO[d.tipo]} · {d.status_nome}
            </p>
            <p className="text-sm text-slate-700">
              Solicitada em {formatarDataHora(d.criado_em)}
              {d.data_constatacao && ` · defeito percebido em ${formatarData(d.data_constatacao)}`}
            </p>
            <p className="whitespace-pre-line">{d.motivo}</p>
            <ul className="list-disc pl-5 text-sm">
              {d.itens.map((item) => (
                <li key={item.id}>
                  {item.quantidade} × {item.nome} (SKU {item.sku})
                  {item.destino &&
                    ` — ${item.destino === "VENDAVEL" ? "voltou ao estoque" : "avariado (perda)"}`}
                </li>
              ))}
            </ul>
            {d.valor_estorno_centavos !== null && (
              <p className="text-sm">Estorno aprovado: {formatarMoeda(d.valor_estorno_centavos)}</p>
            )}
            {d.instrucoes_envio && (
              <p className="text-sm">Instruções enviadas: {d.instrucoes_envio}</p>
            )}
            {d.justificativa_recusa && <p className="text-sm">Recusa: {d.justificativa_recusa}</p>}
            <AcoesDevolucao pedido={pedido} devolucao={d} aoAtualizar={aoAtualizar} />
          </li>
        ))}
      </ul>
    </Secao>
  );
}
