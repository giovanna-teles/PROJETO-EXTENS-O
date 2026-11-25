import { useState } from "react";

import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { api } from "../../servicos/api";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarDataHora } from "../../utilitarios/formatacao";

interface Backup {
  nome: string;
  tamanho_bytes: number;
  criado_em: string;
}

interface SituacaoBackups {
  pasta: string;
  retencao_dias: number;
  automatico: boolean;
  backups: Backup[];
}

const backupsApi = {
  listar: (signal?: AbortSignal) => api.get<SituacaoBackups>("/admin/backups", signal),
  gerar: () => api.post<Backup>("/admin/backups"),
};

function tamanho(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** RF-ADM-23 / RNF-08: backups (diário automático + sob demanda). */
export function PaginaBackup() {
  useTituloPagina("Backup");
  const [versao, setVersao] = useState(0);
  const [mensagem, setMensagem] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(
    null,
  );
  const [gerando, setGerando] = useState(false);
  const { dados, erro, carregando } = useCarregar((signal) => backupsApi.listar(signal), [versao]);

  const gerar = async () => {
    setGerando(true);
    try {
      const novo = await backupsApi.gerar();
      setMensagem({ tipo: "sucesso", texto: `Backup gerado: ${novo.nome}.` });
      setVersao((v) => v + 1);
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setGerando(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Backup
      </h1>
      <section
        className="space-y-3 rounded-xl bg-white p-5 shadow-sm"
        aria-labelledby="titulo-como"
      >
        <h2 id="titulo-como" className="text-lg font-semibold text-slate-900">
          Como funciona
        </h2>
        <ul className="list-disc space-y-1 pl-5 text-slate-800">
          <li>
            {dados?.automatico === false
              ? "O backup automático está desligado nesta instalação."
              : "Todo dia, na primeira vez que a loja está aberta, o sistema faz um backup sozinho."}
          </li>
          <li>
            Cada backup guarda o banco de dados, as fotos dos produtos, os comprovantes, os
            documentos fiscais e a chave que protege os dados sensíveis.
          </li>
          <li>
            Backups com mais de {dados?.retencao_dias ?? 30} dias são apagados automaticamente (o
            mais recente nunca é apagado).
          </li>
          <li>
            <strong>Copie a pasta de backups para outro disco ou para a nuvem</strong> com
            frequência: se o computador quebrar, os backups dele vão junto.
          </li>
          <li>
            Para <strong>restaurar</strong>, feche a loja e siga o passo a passo do arquivo
            COMO_ABRIR_NO_LOCALHOST.txt (seção Backup). A restauração é feita pelo terminal para não
            corromper dados com a loja em uso.
          </li>
        </ul>
        {dados && (
          <p className="text-sm break-all text-slate-700">
            Pasta: <span className="font-mono">{dados.pasta}</span>
          </p>
        )}
        <Botao carregando={gerando} onClick={gerar}>
          Fazer backup agora
        </Botao>
      </section>
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <section aria-labelledby="titulo-lista-backups" className="space-y-3">
        <h2 id="titulo-lista-backups" className="text-lg font-semibold text-slate-900">
          Backups existentes
        </h2>
        {carregando && <Carregando />}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        {dados && !carregando && dados.backups.length === 0 && (
          <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">Nenhum backup ainda.</p>
        )}
        {dados && !carregando && dados.backups.length > 0 && (
          <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
            <table className="w-full text-left">
              <caption className="sr-only">Backups existentes</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-3">
                    Data
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Arquivo
                  </th>
                  <th scope="col" className="px-4 py-3 text-right">
                    Tamanho
                  </th>
                </tr>
              </thead>
              <tbody>
                {dados.backups.map((b) => (
                  <tr key={b.nome} className="border-t border-slate-200">
                    <td className="px-4 py-3 whitespace-nowrap">{formatarDataHora(b.criado_em)}</td>
                    <td className="px-4 py-3 font-mono text-sm break-all">{b.nome}</td>
                    <td className="px-4 py-3 text-right">{tamanho(b.tamanho_bytes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
