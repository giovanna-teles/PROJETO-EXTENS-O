import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { NOMES_EVENTO, NOMES_STATUS_EMAIL, adminEmails } from "../../servicos/emails";
import type { EmailSaida } from "../../servicos/emails";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarDataHora } from "../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

function Situacao({ aoMensagem }: { aoMensagem: (m: Mensagem) => void }) {
  const { dados, erro } = useCarregar((signal) => adminEmails.situacao(signal), []);
  const [enviando, setEnviando] = useState(false);
  const testar = async () => {
    setEnviando(true);
    try {
      aoMensagem({ tipo: "sucesso", texto: (await adminEmails.enviarTeste()).mensagem });
    } catch (falha) {
      aoMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };
  if (erro) return <Alerta tipo="erro">{erro}</Alerta>;
  if (!dados) return <Carregando />;
  return (
    <section
      aria-labelledby="titulo-situacao"
      className="space-y-3 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 id="titulo-situacao" className="text-lg font-semibold text-slate-900">
        Configuração de envio
      </h2>
      <p>
        Provedor: <strong>{dados.provedor}</strong>
        <br />
        Remetente: {dados.remetente}
      </p>
      {!dados.envio_real && (
        <Alerta tipo="aviso">
          Os e-mails estão sendo apenas gravados neste computador (pasta dados\emails). Para enviar
          de verdade, configure o SMTP no arquivo .env (pendência P-08).
        </Alerta>
      )}
      {dados.falhas > 0 && (
        <Alerta tipo="erro">
          {dados.falhas} e-mail(s) não puderam ser enviados depois de várias tentativas. Confira a
          configuração e use “Reenviar”.
        </Alerta>
      )}
      <Botao variante="fantasma" carregando={enviando} onClick={testar}>
        Enviar e-mail de teste para mim
      </Botao>
    </section>
  );
}

function BotaoReenviar({
  email,
  aoReenviar,
}: {
  email: EmailSaida;
  aoReenviar: (m: Mensagem, atualizado?: EmailSaida) => void;
}) {
  const [enviando, setEnviando] = useState(false);
  const reenviar = async () => {
    setEnviando(true);
    try {
      const atualizado = await adminEmails.reenviar(email.id);
      aoReenviar(
        { tipo: "sucesso", texto: `E-mail nº ${email.id} colocado de volta na fila.` },
        atualizado,
      );
    } catch (falha) {
      aoReenviar({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };
  return (
    <Botao
      variante="fantasma"
      carregando={enviando}
      onClick={reenviar}
      className="px-3 py-1 text-sm"
    >
      Reenviar<span className="sr-only"> o e-mail nº {email.id}</span>
    </Botao>
  );
}

/** Etapa 7: acompanhamento dos e-mails automáticos (fila, falhas e reenvio). */
export function PaginaEmails() {
  useTituloPagina("E-mails");
  const [parametros, setParametros] = useSearchParams();
  const status = parametros.get("status") ?? "";
  const pagina = Number(parametros.get("pagina") ?? "1") || 1;
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const { dados, erro, carregando, definirDados } = useCarregar(
    (signal) => adminEmails.listar(status || undefined, pagina, signal),
    [status, pagina],
  );

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const escolhido = String(new FormData(evento.currentTarget).get("status") ?? "");
    setParametros(escolhido ? { status: escolhido } : {});
  };

  const aoReenviar = (m: Mensagem, atualizado?: EmailSaida) => {
    setMensagem(m);
    if (atualizado && dados) {
      definirDados({
        ...dados,
        itens: dados.itens.map((e) => (e.id === atualizado.id ? atualizado : e)),
      });
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        E-mails
      </h1>
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <Situacao aoMensagem={setMensagem} />

      <section aria-labelledby="titulo-lista-emails" className="space-y-4">
        <h2 id="titulo-lista-emails" className="text-lg font-semibold text-slate-900">
          E-mails automáticos
        </h2>
        <form
          role="search"
          aria-label="Filtrar e-mails"
          onSubmit={filtrar}
          className="flex flex-wrap items-end gap-4 rounded-xl bg-white p-5 shadow-sm"
        >
          <CampoSelecao
            rotulo="Situação"
            name="status"
            defaultValue={status}
            opcoes={[
              { valor: "", texto: "Todos" },
              ...Object.entries(NOMES_STATUS_EMAIL).map(([valor, texto]) => ({ valor, texto })),
            ]}
          />
          <Botao type="submit">Filtrar</Botao>
        </form>
        {carregando && <Carregando />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && !carregando && (
          <>
            {dados.itens.length === 0 ? (
              <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
                Nenhum e-mail encontrado.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
                <table className="w-full text-left">
                  <caption className="sr-only">Lista de e-mails</caption>
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th scope="col" className="px-4 py-3">
                        E-mail
                      </th>
                      <th scope="col" className="px-4 py-3">
                        Para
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
                    {dados.itens.map((e) => (
                      <tr key={e.id} className="border-t border-slate-200 align-top">
                        <td className="px-4 py-3">
                          {e.assunto}
                          <span className="block text-sm text-slate-600">
                            {NOMES_EVENTO[e.evento] ?? e.evento} · {formatarDataHora(e.criado_em)}
                            {e.pedido_id !== null && (
                              <>
                                {" · "}
                                <Link
                                  to={`/admin/pedidos/${e.pedido_id}`}
                                  className="font-semibold text-primaria-700 underline"
                                >
                                  ver pedido
                                </Link>
                              </>
                            )}
                          </span>
                        </td>
                        <td className="px-4 py-3 break-all">{e.destinatario}</td>
                        <td
                          className={`px-4 py-3 ${e.status === "FALHOU" ? "font-bold text-perigo-700" : ""}`}
                        >
                          {NOMES_STATUS_EMAIL[e.status]}
                          {e.status === "ENVIADO" && e.enviado_em && (
                            <span className="block text-sm font-normal text-slate-600">
                              {formatarDataHora(e.enviado_em)}
                            </span>
                          )}
                          {e.ultimo_erro && e.status !== "ENVIADO" && (
                            <span className="block text-sm font-normal text-slate-700">
                              {e.tentativas} tentativa(s) · erro: {e.ultimo_erro}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          {(e.status === "FALHOU" || e.status === "ENVIADO") && (
                            <BotaoReenviar email={e} aoReenviar={aoReenviar} />
                          )}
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
      </section>
    </div>
  );
}
