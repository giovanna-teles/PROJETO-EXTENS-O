import { useState } from "react";
import type { FormEvent } from "react";

import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { ErroApi } from "../../servicos/api";
import { adminPosVenda } from "../../servicos/posvenda";
import type { DadosEmpresa } from "../../servicos/posvenda";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarCep, formatarCnpj, formatarTelefone } from "../../utilitarios/formatacao";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

const REGIMES = [
  { valor: "", texto: "Não informado" },
  { valor: "SIMPLES_NACIONAL", texto: "Simples Nacional" },
  { valor: "SIMPLES_EXCESSO_SUBLIMITE", texto: "Simples Nacional — excesso de sublimite" },
  { valor: "REGIME_NORMAL", texto: "Regime normal (Lucro Presumido/Real)" },
];

function Formulario({ inicial }: { inicial: DadosEmpresa }) {
  const [dados, setDados] = useState(inicial);
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [salvando, setSalvando] = useState(false);

  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    const texto = (c: string) => String(f.get(c) ?? "").trim() || null;
    setSalvando(true);
    setErros({});
    try {
      const salvos = await adminPosVenda.salvarEmpresa({
        razao_social: texto("razao_social"),
        nome_fantasia: texto("nome_fantasia"),
        cnpj: texto("cnpj"),
        inscricao_estadual: texto("inscricao_estadual"),
        regime_tributario: texto("regime_tributario") as DadosEmpresa["regime_tributario"],
        telefone: texto("telefone"),
        email_atendimento: texto("email_atendimento"),
        cep: texto("cep"),
        logradouro: texto("logradouro"),
        numero: texto("numero"),
        complemento: texto("complemento"),
        bairro: texto("bairro"),
        cidade: texto("cidade"),
        uf: texto("uf"),
        nfe_serie: Number(f.get("nfe_serie") || 1),
      });
      setDados(salvos);
      setMensagem({ tipo: "sucesso", texto: "Dados da empresa salvos." });
    } catch (falha) {
      if (falha instanceof ErroApi) {
        setErros(Object.fromEntries(falha.detalhes.map((d) => [d.campo, d.mensagem])));
      }
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form
      aria-label="Dados da empresa"
      onSubmit={salvar}
      noValidate
      className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
    >
      <h2 className="text-lg font-semibold text-slate-900">Dados da empresa</h2>
      <p className="text-slate-700">
        Aparecem na página “Trocas, devoluções e contato” (exigência do Decreto 7.962/2013), como
        emitente da NF-e e como remetente das etiquetas. Regime tributário e série da NF-e devem ser
        confirmados pelo contador.
      </p>
      {!dados.dados_completos && (
        <Alerta tipo="aviso">
          Dados incompletos: a NF-e real e as etiquetas do Melhor Envio exigem todos os campos
          obrigatórios.
        </Alerta>
      )}
      {mensagem && (
        <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
          {mensagem.texto}
        </Alerta>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        <Campo
          rotulo="Razão social"
          name="razao_social"
          maxLength={150}
          defaultValue={dados.razao_social ?? ""}
          erro={erros.razao_social}
        />
        <Campo
          rotulo="Nome fantasia"
          name="nome_fantasia"
          maxLength={150}
          defaultValue={dados.nome_fantasia ?? ""}
        />
        <Campo
          rotulo="CNPJ"
          name="cnpj"
          maxLength={18}
          defaultValue={dados.cnpj ? formatarCnpj(dados.cnpj) : ""}
          erro={erros.cnpj}
        />
        <Campo
          rotulo="Inscrição estadual"
          name="inscricao_estadual"
          maxLength={20}
          dica="Número ou ISENTO."
          defaultValue={dados.inscricao_estadual ?? ""}
          erro={erros.inscricao_estadual}
        />
        <CampoSelecao
          rotulo="Regime tributário"
          name="regime_tributario"
          opcoes={REGIMES}
          defaultValue={dados.regime_tributario ?? ""}
          erro={erros.regime_tributario}
        />
        <Campo
          rotulo="Série da NF-e"
          name="nfe_serie"
          type="number"
          min={1}
          max={889}
          defaultValue={dados.nfe_serie}
          erro={erros.nfe_serie}
        />
        <Campo
          rotulo="Telefone de atendimento"
          name="telefone"
          type="tel"
          maxLength={20}
          defaultValue={dados.telefone ? formatarTelefone(dados.telefone) : ""}
          erro={erros.telefone}
        />
        <Campo
          rotulo="E-mail de atendimento"
          name="email_atendimento"
          type="email"
          maxLength={254}
          defaultValue={dados.email_atendimento ?? ""}
          erro={erros.email_atendimento}
        />
      </div>
      <fieldset className="grid gap-4 rounded-lg border border-slate-200 p-3 md:grid-cols-3">
        <legend className="px-1 font-bold">Endereço</legend>
        <Campo
          rotulo="CEP"
          name="cep"
          inputMode="numeric"
          maxLength={9}
          defaultValue={dados.cep ? formatarCep(dados.cep) : ""}
          erro={erros.cep}
        />
        <Campo
          rotulo="Logradouro"
          name="logradouro"
          maxLength={200}
          className="md:col-span-2"
          defaultValue={dados.logradouro ?? ""}
        />
        <Campo rotulo="Número" name="numero" maxLength={20} defaultValue={dados.numero ?? ""} />
        <Campo
          rotulo="Complemento"
          name="complemento"
          maxLength={100}
          defaultValue={dados.complemento ?? ""}
        />
        <Campo rotulo="Bairro" name="bairro" maxLength={100} defaultValue={dados.bairro ?? ""} />
        <Campo
          rotulo="Cidade"
          name="cidade"
          maxLength={100}
          className="md:col-span-2"
          defaultValue={dados.cidade ?? ""}
        />
        <Campo rotulo="UF" name="uf" maxLength={2} defaultValue={dados.uf ?? ""} erro={erros.uf} />
      </fieldset>
      <Botao type="submit" carregando={salvando}>
        Salvar dados da empresa
      </Botao>
    </form>
  );
}

/** Pendência P-09: dados da empresa (emitente da NF-e, remetente e identificação no site). */
export function FormularioEmpresa() {
  const { dados, erro, carregando } = useCarregar((signal) => adminPosVenda.empresa(signal), []);
  if (erro) return <Alerta tipo="erro">{erro}</Alerta>;
  if (carregando || !dados) return <Carregando />;
  return <Formulario inicial={dados} />;
}
