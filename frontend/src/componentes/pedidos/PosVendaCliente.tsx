import { useId, useState } from "react";
import type { FormEvent } from "react";

import { CLASSE_ENTRADA, Campo } from "../formulario/Campo";
import { Alerta } from "../ui/Alerta";
import { Botao } from "../ui/Botao";
import type { Pedido } from "../../servicos/pedidos";
import { NOMES_STATUS_ENVIO, NOMES_TIPO_DEVOLUCAO, posVendaApi } from "../../servicos/posvenda";
import type { Devolucao, Estorno } from "../../servicos/posvenda";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarData, formatarDataHora, formatarMoeda } from "../../utilitarios/formatacao";
import { BotaoCopiar } from "./ComponentesPedido";

type AoAtualizar = (pedido: Pedido) => void;
const DICA_CHAVE_PIX = "CPF, CNPJ, e-mail, celular com +55 ou chave aleatória.";
const CLASSE_LINK = "font-semibold text-primaria-700 underline";

/** RN-DEV-03: cancela pedido não enviado; se já pago, pede a chave Pix para o estorno. */
export function CancelarPedido({
  pedido,
  aoAtualizar,
}: {
  pedido: Pedido;
  aoAtualizar: AoAtualizar;
}) {
  const [confirmando, setConfirmando] = useState(false);
  const [cancelando, setCancelando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [chavePix, setChavePix] = useState("");
  const exigeChave = pedido.posvenda.cancelamento_exige_chave_pix;
  const pago = pedido.status !== "AGUARDANDO_PAGAMENTO";

  const cancelar = async () => {
    if (exigeChave && !chavePix.trim()) {
      setErro("Informe a chave Pix para receber o estorno.");
      return;
    }
    setCancelando(true);
    setErro(null);
    try {
      aoAtualizar(await posVendaApi.cancelar(pedido.numero, exigeChave ? chavePix.trim() : null));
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
      {erro && (
        <Alerta tipo="erro" focar>
          {erro}
        </Alerta>
      )}
      <p className="font-semibold">Tem certeza que deseja cancelar o pedido {pedido.numero}?</p>
      {pago && (
        <p className="text-slate-800">
          O pedido já foi pago: o valor integral de{" "}
          <strong>{formatarMoeda(pedido.total_centavos)}</strong> será devolvido
          {exigeChave
            ? " por Pix para a chave que você informar."
            : " pelo mesmo meio de pagamento."}
        </p>
      )}
      {exigeChave && (
        <Campo
          rotulo="Chave Pix para receber o estorno"
          obrigatorio
          dica={DICA_CHAVE_PIX}
          value={chavePix}
          onChange={(e) => setChavePix(e.target.value)}
          autoComplete="off"
          maxLength={77}
        />
      )}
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

export function EnvioCliente({ pedido }: { pedido: Pedido }) {
  const envio = pedido.posvenda.envio;
  if (!envio) return null;
  return (
    <div className="space-y-2">
      <p>
        {envio.transportadora} {envio.servico} · <strong>{NOMES_STATUS_ENVIO[envio.status]}</strong>
      </p>
      {envio.codigo_rastreio && (
        <p className="flex flex-wrap items-center gap-2">
          Código de rastreio:{" "}
          <span className="font-mono font-semibold">{envio.codigo_rastreio}</span>
          <BotaoCopiar texto={envio.codigo_rastreio} rotulo="Copiar código" />
        </p>
      )}
      {envio.url_rastreio && (
        <a
          href={envio.url_rastreio}
          target="_blank"
          rel="noreferrer noopener"
          className={CLASSE_LINK}
        >
          Acompanhar no site da transportadora (abre em nova aba)
        </a>
      )}
      {envio.eventos_rastreio.length > 0 && (
        <ul className="list-disc pl-5 text-sm text-slate-800">
          {envio.eventos_rastreio.map((evento, i) => (
            <li key={i}>
              {evento.data ? `${formatarDataHora(evento.data)} — ` : ""}
              {evento.descricao}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function NotasFiscaisCliente({ pedido }: { pedido: Pedido }) {
  const notas = pedido.posvenda.notas_fiscais;
  if (notas.length === 0) return null;
  return (
    <ul className="space-y-2">
      {notas.map((nota) => (
        <li key={nota.id} className="rounded-lg bg-slate-50 p-3">
          <p className="font-semibold">
            NF-e {nota.tipo === "SAIDA" ? "de venda" : "de devolução"} nº {nota.numero} · série{" "}
            {nota.serie}
          </p>
          {nota.chave_acesso && (
            <p className="font-mono text-sm break-all">Chave: {nota.chave_acesso}</p>
          )}
          <p className="mt-1 flex flex-wrap gap-4">
            {nota.tem_danfe && (
              <a
                href={posVendaApi.urlNota(pedido.numero, nota.id, "danfe")}
                className={CLASSE_LINK}
              >
                Baixar DANFE (PDF)
              </a>
            )}
            {nota.tem_xml && (
              <a href={posVendaApi.urlNota(pedido.numero, nota.id, "xml")} className={CLASSE_LINK}>
                Baixar XML
              </a>
            )}
          </p>
        </li>
      ))}
    </ul>
  );
}

function InformarChave({
  pedido,
  estorno,
  aoAtualizar,
}: {
  pedido: Pedido;
  estorno: Estorno;
  aoAtualizar: AoAtualizar;
}) {
  const [chave, setChave] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    setEnviando(true);
    setErro(null);
    try {
      aoAtualizar(await posVendaApi.informarChavePix(pedido.numero, estorno.id, chave.trim()));
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setEnviando(false);
    }
  };
  return (
    <form onSubmit={enviar} className="space-y-2" aria-label="Informar chave Pix" noValidate>
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      <Campo
        rotulo="Chave Pix para receber o estorno"
        obrigatorio
        dica={DICA_CHAVE_PIX}
        value={chave}
        onChange={(e) => setChave(e.target.value)}
        autoComplete="off"
        maxLength={77}
      />
      <Botao type="submit" carregando={enviando}>
        Enviar chave Pix
      </Botao>
    </form>
  );
}

export function EstornosCliente({
  pedido,
  aoAtualizar,
}: {
  pedido: Pedido;
  aoAtualizar: AoAtualizar;
}) {
  const estornos = pedido.posvenda.estornos;
  if (estornos.length === 0) return null;
  return (
    <ul className="space-y-3">
      {estornos.map((estorno) => (
        <li key={estorno.id} className="space-y-2 rounded-lg bg-slate-50 p-3">
          <p>
            Estorno de <strong>{formatarMoeda(estorno.valor_centavos)}</strong> ·{" "}
            {estorno.status === "CONCLUIDO"
              ? `realizado em ${formatarDataHora(estorno.concluido_em)}`
              : "em andamento"}
          </p>
          {estorno.aguardando_chave_pix && (
            <InformarChave pedido={pedido} estorno={estorno} aoAtualizar={aoAtualizar} />
          )}
          {estorno.status === "PENDENTE" && !estorno.aguardando_chave_pix && (
            <p className="text-sm text-slate-700">
              {estorno.metodo === "GATEWAY"
                ? "O valor será devolvido pelo mesmo meio de pagamento."
                : "A loja fará o Pix para a chave informada."}
            </p>
          )}
          {estorno.tem_comprovante && (
            <a
              href={posVendaApi.urlComprovanteEstorno(pedido.numero, estorno.id)}
              className={CLASSE_LINK}
            >
              Ver comprovante do estorno
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}

function CartaoDevolucao({ devolucao }: { devolucao: Devolucao }) {
  return (
    <li className="space-y-2 rounded-lg bg-slate-50 p-3">
      <p className="font-semibold">
        Devolução nº {devolucao.id} · {NOMES_TIPO_DEVOLUCAO[devolucao.tipo]} ·{" "}
        {devolucao.status_nome}
      </p>
      <p className="text-sm text-slate-700">
        Solicitada em {formatarDataHora(devolucao.criado_em)}
      </p>
      <ul className="list-disc pl-5 text-sm">
        {devolucao.itens.map((item) => (
          <li key={item.id}>
            {item.quantidade} × {item.nome}
          </li>
        ))}
      </ul>
      {devolucao.instrucoes_envio && devolucao.status === "APROVADA" && (
        <Alerta tipo="info">
          <strong>Como enviar o produto de volta (frete por conta da loja):</strong>
          <span className="block whitespace-pre-line">{devolucao.instrucoes_envio}</span>
        </Alerta>
      )}
      {devolucao.valor_estorno_centavos !== null && devolucao.status !== "RECUSADA" && (
        <p className="text-sm">
          Valor a ser estornado: <strong>{formatarMoeda(devolucao.valor_estorno_centavos)}</strong>
        </p>
      )}
      {devolucao.justificativa_recusa && (
        <Alerta tipo="aviso">Motivo da recusa: {devolucao.justificativa_recusa}</Alerta>
      )}
    </li>
  );
}

export function DevolucoesCliente({ pedido }: { pedido: Pedido }) {
  const devolucoes = pedido.posvenda.devolucoes;
  if (devolucoes.length === 0) return null;
  return (
    <ul className="space-y-3">
      {devolucoes.map((d) => (
        <CartaoDevolucao key={d.id} devolucao={d} />
      ))}
    </ul>
  );
}

function hojeIso(): string {
  const agora = new Date();
  const local = new Date(agora.getTime() - agora.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

/** RF-CLI-14: arrependimento (7 dias) ou defeito (90 dias), por item e quantidade. */
export function SolicitarDevolucao({
  pedido,
  aoAtualizar,
}: {
  pedido: Pedido;
  aoAtualizar: AoAtualizar;
}) {
  const posvenda = pedido.posvenda;
  const idTipo = useId();
  const idMotivo = useId();
  const dentroArrependimento =
    posvenda.arrependimento_ate !== null && hojeIso() <= posvenda.arrependimento_ate;
  const [aberto, setAberto] = useState(false);
  const [tipo, setTipo] = useState<"ARREPENDIMENTO" | "DEFEITO">(
    dentroArrependimento ? "ARREPENDIMENTO" : "DEFEITO",
  );
  const [quantidades, setQuantidades] = useState<Record<number, number>>({});
  const [motivo, setMotivo] = useState("");
  const [dataConstatacao, setDataConstatacao] = useState("");
  const [chavePix, setChavePix] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (!posvenda.pode_solicitar_devolucao && !sucesso) return null;
  if (sucesso) return <Alerta tipo="sucesso">{sucesso}</Alerta>;
  if (!aberto)
    return (
      <div className="space-y-2">
        {posvenda.arrependimento_ate && (
          <p className="text-sm text-slate-700">
            {dentroArrependimento
              ? `Você pode desistir da compra até ${formatarData(posvenda.arrependimento_ate)} (7 dias do recebimento). Para defeitos, o prazo é de 90 dias.`
              : "O prazo de arrependimento (7 dias) terminou. Para defeitos, o prazo é de 90 dias."}
          </p>
        )}
        <Botao variante="fantasma" onClick={() => setAberto(true)}>
          Solicitar devolução
        </Botao>
      </div>
    );

  const itensPorId = new Map(pedido.itens.map((i) => [i.id, i]));
  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const itens = Object.entries(quantidades)
      .filter(([, q]) => q > 0)
      .map(([id, quantidade]) => ({ item_pedido_id: Number(id), quantidade }));
    if (itens.length === 0) {
      setErro("Escolha ao menos um item e a quantidade a devolver.");
      return;
    }
    setEnviando(true);
    setErro(null);
    try {
      const atualizado = await posVendaApi.solicitarDevolucao(pedido.numero, {
        tipo,
        motivo: motivo.trim(),
        data_constatacao: tipo === "DEFEITO" ? dataConstatacao || null : null,
        itens,
        chave_pix: posvenda.devolucao_exige_chave_pix ? chavePix.trim() || null : null,
      });
      const ultima = atualizado.posvenda.devolucoes.at(-1);
      setSucesso(
        `Recebemos sua solicitação de devolução${ultima ? ` nº ${ultima.id}` : ""}. A loja vai analisar e enviar as instruções por aqui.`,
      );
      aoAtualizar(atualizado);
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <form onSubmit={enviar} className="space-y-4" aria-label="Solicitar devolução" noValidate>
      {erro && (
        <Alerta tipo="erro" focar>
          {erro}
        </Alerta>
      )}
      <fieldset className="space-y-2">
        <legend id={idTipo} className="font-semibold">
          Motivo da devolução
        </legend>
        <label className="flex items-start gap-2">
          <input
            type="radio"
            name="tipo-devolucao"
            className="mt-1.5"
            checked={tipo === "ARREPENDIMENTO"}
            disabled={!dentroArrependimento}
            onChange={() => setTipo("ARREPENDIMENTO")}
          />
          <span>
            Desisti da compra (arrependimento)
            <span className="block text-sm text-slate-700">
              {dentroArrependimento
                ? `Até ${formatarData(posvenda.arrependimento_ate)}. Devolvemos o valor pago, incluindo o frete.`
                : "Prazo de 7 dias encerrado."}
            </span>
          </span>
        </label>
        <label className="flex items-start gap-2">
          <input
            type="radio"
            name="tipo-devolucao"
            className="mt-1.5"
            checked={tipo === "DEFEITO"}
            onChange={() => setTipo("DEFEITO")}
          />
          <span>
            O produto tem defeito
            <span className="block text-sm text-slate-700">
              Até 90 dias da data em que percebeu.
            </span>
          </span>
        </label>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="font-semibold">Itens e quantidades a devolver</legend>
        {posvenda.itens_devolviveis.map(({ item_pedido_id, quantidade }) => {
          const item = itensPorId.get(item_pedido_id);
          return (
            <Campo
              key={item_pedido_id}
              rotulo={`${item?.nome ?? "Item"} (até ${quantidade})`}
              type="number"
              min={0}
              max={quantidade}
              inputMode="numeric"
              value={quantidades[item_pedido_id] ?? 0}
              onChange={(e) =>
                setQuantidades((atual) => ({
                  ...atual,
                  [item_pedido_id]: Math.max(0, Math.min(quantidade, Number(e.target.value) || 0)),
                }))
              }
              className="max-w-xs"
            />
          );
        })}
      </fieldset>

      {tipo === "DEFEITO" && (
        <Campo
          rotulo="Data em que percebeu o defeito"
          type="date"
          obrigatorio
          max={hojeIso()}
          value={dataConstatacao}
          onChange={(e) => setDataConstatacao(e.target.value)}
          className="max-w-xs"
        />
      )}

      <div>
        <label htmlFor={idMotivo} className="mb-1 block font-semibold text-slate-800">
          Conte o que aconteceu{" "}
          <span className="text-perigo-700" aria-hidden="true">
            *
          </span>
        </label>
        <textarea
          id={idMotivo}
          required
          aria-required
          minLength={10}
          maxLength={1000}
          rows={4}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
          aria-describedby={`${idMotivo}-dica`}
          className={CLASSE_ENTRADA}
        />
        <p id={`${idMotivo}-dica`} className="mt-1 text-sm text-slate-600">
          Mínimo de 10 caracteres.
        </p>
      </div>

      {posvenda.devolucao_exige_chave_pix && (
        <Campo
          rotulo="Chave Pix para receber o estorno"
          obrigatorio
          dica={DICA_CHAVE_PIX}
          value={chavePix}
          onChange={(e) => setChavePix(e.target.value)}
          autoComplete="off"
          maxLength={77}
        />
      )}

      <div className="flex flex-wrap gap-2">
        <Botao type="submit" carregando={enviando}>
          Enviar solicitação
        </Botao>
        <Botao variante="fantasma" onClick={() => setAberto(false)}>
          Voltar
        </Botao>
      </div>
    </form>
  );
}
