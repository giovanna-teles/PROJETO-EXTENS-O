import type { FormEvent } from "react";
import { useSearchParams } from "react-router";

import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { Paginacao } from "../../componentes/ui/Paginacao";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { admin } from "../../servicos/admin";
import type { RegistroAuditoria } from "../../servicos/tipos";
import { formatarDataHora } from "../../utilitarios/formatacao";

/** Converte "CLIENTE_BLOQUEADO" em "Cliente bloqueado". */
export function descreverAcao(acao: string): string {
  const texto = acao.toLowerCase().replaceAll("_", " ");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

function Detalhes({ registro }: { registro: RegistroAuditoria }) {
  if (!registro.dados_antes && !registro.dados_depois) return <span>—</span>;
  return (
    <details>
      <summary className="cursor-pointer font-semibold text-primaria-700">Ver dados</summary>
      <pre className="mt-2 max-w-md overflow-x-auto rounded bg-slate-100 p-2 text-xs">
        {JSON.stringify({ antes: registro.dados_antes, depois: registro.dados_depois }, null, 2)}
      </pre>
    </details>
  );
}

export function PaginaAuditoria() {
  useTituloPagina("Auditoria");
  const [parametros, setParametros] = useSearchParams();
  const filtro = {
    acao: parametros.get("acao") ?? "",
    usuario_id: parametros.get("usuario_id") ?? "",
    pagina: Number(parametros.get("pagina") ?? "1") || 1,
  };
  const acoes = useCarregar(admin.listarAcoesAuditoria, []);
  const { dados, erro, carregando } = useCarregar(
    (signal) => admin.listarAuditoria(filtro, signal),
    [filtro.acao, filtro.usuario_id, filtro.pagina],
  );

  const filtrar = (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const form = new FormData(evento.currentTarget);
    const novos: Record<string, string> = {};
    for (const chave of ["acao", "usuario_id"]) {
      const valor = String(form.get(chave) ?? "").trim();
      if (valor) novos[chave] = valor;
    }
    setParametros(novos);
  };

  return (
    <section aria-labelledby="titulo-auditoria">
      <h1
        id="titulo-auditoria"
        className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
      >
        Auditoria
      </h1>
      <p className="mt-1 text-slate-700">
        Registro permanente de acessos e alterações. Dados pessoais aparecem mascarados (LGPD).
      </p>

      <form
        role="search"
        aria-label="Filtrar auditoria"
        onSubmit={filtrar}
        className="mt-4 grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-3 md:items-end"
      >
        <CampoSelecao
          rotulo="Ação"
          name="acao"
          defaultValue={filtro.acao}
          key={acoes.dados?.length ?? 0}
          opcoes={[
            { valor: "", texto: "Todas" },
            ...(acoes.dados ?? []).map((a) => ({ valor: a, texto: descreverAcao(a) })),
          ]}
        />
        <Campo
          rotulo="ID do usuário"
          name="usuario_id"
          inputMode="numeric"
          pattern="[0-9]*"
          defaultValue={filtro.usuario_id}
        />
        <Botao type="submit">Filtrar</Botao>
      </form>

      <div className="mt-6">
        {carregando && <Carregando />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && !carregando && (
          <>
            <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Registros de auditoria</caption>
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th scope="col" className="px-3 py-3">
                      Data/hora
                    </th>
                    <th scope="col" className="px-3 py-3">
                      Ação
                    </th>
                    <th scope="col" className="px-3 py-3">
                      Usuário
                    </th>
                    <th scope="col" className="px-3 py-3">
                      Registro
                    </th>
                    <th scope="col" className="px-3 py-3">
                      IP
                    </th>
                    <th scope="col" className="px-3 py-3">
                      Detalhes
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {dados.itens.map((r) => (
                    <tr key={r.id} className="border-t border-slate-200 align-top">
                      <td className="px-3 py-2 whitespace-nowrap">
                        {formatarDataHora(r.criado_em)}
                      </td>
                      <td className="px-3 py-2">{descreverAcao(r.acao)}</td>
                      <td className="px-3 py-2">{r.usuario_id ?? "—"}</td>
                      <td className="px-3 py-2">
                        {r.entidade ? `${r.entidade} #${r.entidade_id ?? ""}` : "—"}
                      </td>
                      <td className="px-3 py-2">{r.ip ?? "—"}</td>
                      <td className="px-3 py-2">
                        <Detalhes registro={r} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacao
              pagina={dados.pagina}
              totalPaginas={dados.total_paginas}
              total={dados.total}
              aoMudar={(pagina) => {
                const novos = new URLSearchParams(parametros);
                novos.set("pagina", String(pagina));
                setParametros(novos);
              }}
            />
          </>
        )}
      </div>
    </section>
  );
}
