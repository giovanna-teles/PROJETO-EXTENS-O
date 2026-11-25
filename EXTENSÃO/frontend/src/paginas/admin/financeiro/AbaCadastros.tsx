import { useState } from "react";
import type { FormEvent } from "react";

import { CaixaSelecao } from "../../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../../componentes/formulario/Campo";
import { CampoSelecao } from "../../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../../componentes/ui/Alerta";
import { Botao } from "../../../componentes/ui/Botao";
import { Carregando } from "../../../componentes/ui/Carregando";
import { useCarregar } from "../../../hooks/useCarregar";
import { ErroApi } from "../../../servicos/api";
import { NOMES_GRUPO_DRE, financeiroApi } from "../../../servicos/financeiro";
import type { ConfiguracoesFinanceiro, GrupoDre } from "../../../servicos/financeiro";
import { mensagemErro } from "../../../utilitarios/erros";
import { formatarCnpj, formatarCpf } from "../../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

function erros(falha: unknown): Record<string, string> {
  return falha instanceof ErroApi
    ? Object.fromEntries(falha.detalhes.map((d) => [d.campo, d.mensagem]))
    : {};
}

function PlanoDeContas() {
  const [versao, setVersao] = useState(0);
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [errosCampo, setErrosCampo] = useState<Record<string, string>>({});
  const { dados, erro } = useCarregar((signal) => financeiroApi.categorias(signal), [versao]);

  const criar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const f = new FormData(formulario);
    const grupo = String(f.get("grupo_dre")) as GrupoDre;
    const receita = grupo === "RECEITA_BRUTA" || grupo === "OUTRAS_RECEITAS";
    try {
      await financeiroApi.criarCategoria({
        nome: String(f.get("nome") ?? "").trim(),
        tipo: receita ? "RECEITA" : "DESPESA",
        grupo_dre: grupo,
        eh_ativo: true,
      });
      formulario.reset();
      setErrosCampo({});
      setMensagem({ tipo: "sucesso", texto: "Categoria criada." });
      setVersao((v) => v + 1);
    } catch (falha) {
      setErrosCampo(erros(falha));
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  return (
    <section aria-labelledby="titulo-plano" className="space-y-3 rounded-xl bg-white p-5 shadow-sm">
      <h2 id="titulo-plano" className="text-lg font-semibold text-slate-900">
        Plano de contas
      </h2>
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {!dados ? (
        <Carregando />
      ) : (
        <ul className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {dados.map((c) => (
            <li key={c.id} className={c.eh_ativo ? "" : "text-slate-600 line-through"}>
              {c.nome}{" "}
              <span className="text-sm text-slate-600">
                ({NOMES_GRUPO_DRE[c.grupo_dre]}
                {c.codigo_sistema ? " · usada pelo sistema" : ""})
              </span>
            </li>
          ))}
        </ul>
      )}
      <form
        aria-label="Nova categoria"
        onSubmit={criar}
        noValidate
        className="grid gap-3 border-t border-slate-200 pt-3 md:grid-cols-3 md:items-end"
      >
        {mensagem && (
          <div className="md:col-span-3">
            <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>
          </div>
        )}
        <Campo rotulo="Nova categoria" name="nome" maxLength={80} required erro={errosCampo.nome} />
        <CampoSelecao
          rotulo="Grupo na DRE"
          name="grupo_dre"
          defaultValue="DESPESAS_OPERACIONAIS"
          opcoes={Object.entries(NOMES_GRUPO_DRE).map(([valor, texto]) => ({ valor, texto }))}
          erro={errosCampo.grupo_dre}
        />
        <Botao type="submit">Adicionar categoria</Botao>
      </form>
    </section>
  );
}

function Fornecedores() {
  const [versao, setVersao] = useState(0);
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [errosCampo, setErrosCampo] = useState<Record<string, string>>({});
  const { dados, erro } = useCarregar((signal) => financeiroApi.fornecedores(signal), [versao]);

  const criar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const f = new FormData(formulario);
    const texto = (c: string) => String(f.get(c) ?? "").trim() || null;
    try {
      await financeiroApi.criarFornecedor({
        razao_social: texto("razao_social") ?? "",
        cnpj_cpf: texto("cnpj_cpf"),
        contato: texto("contato"),
        email: texto("email"),
        telefone: texto("telefone"),
        eh_ativo: true,
      });
      formulario.reset();
      setErrosCampo({});
      setMensagem({ tipo: "sucesso", texto: "Fornecedor cadastrado." });
      setVersao((v) => v + 1);
    } catch (falha) {
      setErrosCampo(erros(falha));
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  const documento = (doc: string | null) =>
    !doc ? "—" : doc.length === 11 ? formatarCpf(doc) : formatarCnpj(doc);

  return (
    <section
      aria-labelledby="titulo-fornecedores"
      className="space-y-3 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 id="titulo-fornecedores" className="text-lg font-semibold text-slate-900">
        Fornecedores
      </h2>
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {!dados ? (
        <Carregando />
      ) : dados.length === 0 ? (
        <p className="text-slate-700">Nenhum fornecedor cadastrado.</p>
      ) : (
        <ul className="divide-y divide-slate-200">
          {dados.map((x) => (
            <li key={x.id} className="py-2">
              <strong>{x.razao_social}</strong>{" "}
              <span className="text-sm text-slate-600">
                {documento(x.cnpj_cpf)}
                {x.contato && ` · ${x.contato}`}
                {x.email && ` · ${x.email}`}
              </span>
            </li>
          ))}
        </ul>
      )}
      <form
        aria-label="Novo fornecedor"
        onSubmit={criar}
        noValidate
        className="grid gap-3 border-t border-slate-200 pt-3 md:grid-cols-2"
      >
        {mensagem && (
          <div className="md:col-span-2">
            <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>
          </div>
        )}
        <Campo
          rotulo="Razão social ou nome"
          name="razao_social"
          obrigatorio
          maxLength={150}
          erro={errosCampo.razao_social}
        />
        <Campo rotulo="CPF ou CNPJ" name="cnpj_cpf" maxLength={18} erro={errosCampo.cnpj_cpf} />
        <Campo rotulo="Contato" name="contato" maxLength={100} />
        <Campo rotulo="E-mail" name="email" type="email" maxLength={254} erro={errosCampo.email} />
        <Campo
          rotulo="Telefone"
          name="telefone"
          type="tel"
          maxLength={20}
          erro={errosCampo.telefone}
        />
        <div className="flex items-end">
          <Botao type="submit">Cadastrar fornecedor</Botao>
        </div>
      </form>
    </section>
  );
}

function Configuracoes({ inicial }: { inicial: ConfiguracoesFinanceiro }) {
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [salvando, setSalvando] = useState(false);
  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const percentual = Number(String(f.get("aliquota") ?? "0").replace(",", "."));
    if (!Number.isFinite(percentual) || percentual < 0 || percentual > 50) {
      setMensagem({ tipo: "erro", texto: "A alíquota deve ficar entre 0 e 50%." });
      return;
    }
    setSalvando(true);
    try {
      await financeiroApi.salvarConfiguracoes({
        aliquota_imposto_estimada_bp: Math.round(percentual * 100),
        dias_alerta_contas: Number(f.get("dias") || 7),
        resumo_diario_ativo: f.get("resumo") === "on",
      });
      setMensagem({ tipo: "sucesso", texto: "Configurações do financeiro salvas." });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };
  return (
    <form
      aria-label="Configurações do financeiro"
      onSubmit={salvar}
      noValidate
      className="grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-2"
    >
      <h2 className="text-lg font-semibold text-slate-900 md:col-span-2">
        Configurações do financeiro
      </h2>
      {mensagem && (
        <div className="md:col-span-2">
          <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
            {mensagem.texto}
          </Alerta>
        </div>
      )}
      <Campo
        rotulo="Alíquota estimada de impostos (%)"
        name="aliquota"
        inputMode="decimal"
        defaultValue={String(inicial.aliquota_imposto_estimada_bp / 100).replace(".", ",")}
        dica="Só para a DRE gerencial (ex.: 6 para 6%). 0 = usa as guias lançadas. Confirme o valor com o contador."
      />
      <Campo
        rotulo="Avisar contas a pagar com quantos dias de antecedência"
        name="dias"
        type="number"
        min={1}
        max={30}
        defaultValue={inicial.dias_alerta_contas}
      />
      <div className="md:col-span-2">
        <CaixaSelecao name="resumo" defaultChecked={inicial.resumo_diario_ativo}>
          Enviar todo dia, às 7 h, o resumo das contas a pagar por e-mail
        </CaixaSelecao>
      </div>
      <div>
        <Botao type="submit" carregando={salvando}>
          Salvar configurações
        </Botao>
      </div>
    </form>
  );
}

/** RF-ADM-17: plano de contas, fornecedores e configurações. */
export function AbaCadastros() {
  const config = useCarregar((signal) => financeiroApi.configuracoes(signal), []);
  return (
    <div className="space-y-6">
      {config.dados && <Configuracoes inicial={config.dados} />}
      {config.erro && <Alerta tipo="erro">{config.erro}</Alerta>}
      <PlanoDeContas />
      <Fornecedores />
    </div>
  );
}
