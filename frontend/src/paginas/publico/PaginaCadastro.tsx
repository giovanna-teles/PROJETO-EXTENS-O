import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { CartaoFormulario } from "../../componentes/layout/CartaoFormulario";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useSessao } from "../../contexto/SessaoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { autenticacao } from "../../servicos/autenticacao";
import type { TipoPessoa } from "../../servicos/tipos";
import { aplicarErrosApi } from "../../utilitarios/erros";
import { mascararCnpj, mascararCpf, mascararTelefone } from "../../utilitarios/mascaras";
import {
  problemasSenha,
  validarCnpj,
  validarCpf,
  validarTelefone,
} from "../../utilitarios/validacao";

// Um único esquema; os campos específicos de PF/PJ são exigidos conforme o tipo escolhido.
const esquema = z
  .object({
    tipo_pessoa: z.enum(["PF", "PJ"]),
    nome: z.string().trim().min(3, "Informe o nome completo."),
    email: z.email("Informe um e-mail válido."),
    telefone: z.string().refine(validarTelefone, "Telefone inválido. Informe DDD + número."),
    cpf: z.string(),
    data_nascimento: z.string(),
    cnpj: z.string(),
    razao_social: z.string(),
    nome_fantasia: z.string(),
    inscricao_estadual: z.string(),
    senha: z.string(),
    confirmar_senha: z.string(),
    aceite_termos: z
      .boolean()
      .refine((v) => v, "É necessário aceitar os Termos de Uso e a Política de Privacidade."),
  })
  .superRefine((dados, ctx) => {
    const erro = (path: string, message: string) =>
      ctx.addIssue({ code: "custom", path: [path], message });
    if (dados.tipo_pessoa === "PF") {
      if (!validarCpf(dados.cpf)) erro("cpf", "CPF inválido.");
      if (!dados.data_nascimento) erro("data_nascimento", "Informe a data de nascimento.");
    } else {
      if (!validarCnpj(dados.cnpj)) erro("cnpj", "CNPJ inválido.");
      if (dados.razao_social.trim().length < 3) erro("razao_social", "Informe a razão social.");
      if (!dados.inscricao_estadual.trim())
        erro("inscricao_estadual", "Informe a inscrição estadual ou ISENTO.");
    }
    const problemas = problemasSenha(dados.senha);
    if (problemas[0]) erro("senha", problemas[0]);
    if (dados.senha !== dados.confirmar_senha) erro("confirmar_senha", "As senhas não conferem.");
  });
type Dados = z.infer<typeof esquema>;

const CAMPOS = [
  "nome", "email", "telefone", "cpf", "data_nascimento", "cnpj", "razao_social",
  "nome_fantasia", "inscricao_estadual", "senha", "aceite_termos",
] as const; // prettier-ignore

export function PaginaCadastro() {
  useTituloPagina("Criar conta");
  const navegar = useNavigate();
  const { definirUsuario } = useSessao();
  const [erroGeral, setErroGeral] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: {
      tipo_pessoa: "PF",
      nome: "", email: "", telefone: "", cpf: "", data_nascimento: "", cnpj: "",
      razao_social: "", nome_fantasia: "", inscricao_estadual: "", senha: "",
      confirmar_senha: "", aceite_termos: false,
    }, // prettier-ignore
  });
  const tipo: TipoPessoa = watch("tipo_pessoa");

  const comMascara =
    (campo: "cpf" | "cnpj" | "telefone", mascara: (v: string) => string) =>
    (evento: React.ChangeEvent<HTMLInputElement>) =>
      setValue(campo, mascara(evento.target.value), { shouldValidate: !!errors[campo] });

  const enviar = async (dados: Dados) => {
    setErroGeral(null);
    const base = {
      nome: dados.nome,
      email: dados.email,
      senha: dados.senha,
      telefone: dados.telefone,
      aceite_termos: dados.aceite_termos,
    };
    try {
      const resposta = await autenticacao.cadastrar(
        dados.tipo_pessoa === "PF"
          ? { ...base, tipo_pessoa: "PF", cpf: dados.cpf, data_nascimento: dados.data_nascimento }
          : {
              ...base,
              tipo_pessoa: "PJ",
              cnpj: dados.cnpj,
              razao_social: dados.razao_social,
              nome_fantasia: dados.nome_fantasia || undefined,
              inscricao_estadual: dados.inscricao_estadual,
            },
      );
      definirUsuario(resposta.usuario);
      navegar("/minha-conta", { state: { cadastroRealizado: true } });
    } catch (erro) {
      setErroGeral(aplicarErrosApi(erro, setError, CAMPOS));
    }
  };

  const opcaoTipo = (valor: TipoPessoa, texto: string) => (
    <label
      className={`flex flex-1 cursor-pointer items-center gap-2 rounded-lg border-2 px-4 py-3 font-semibold ${
        tipo === valor ? "border-primaria-600 bg-primaria-50" : "border-slate-300"
      }`}
    >
      <input
        type="radio"
        value={valor}
        className="accent-primaria-600"
        {...register("tipo_pessoa")}
      />
      {texto}
    </label>
  );

  return (
    <CartaoFormulario
      titulo="Criar conta"
      largura="max-w-2xl"
      subtitulo="Campos marcados com * são obrigatórios."
    >
      <form noValidate onSubmit={handleSubmit(enviar)} className="space-y-5">
        {erroGeral && (
          <Alerta tipo="erro" focar>
            {erroGeral}
          </Alerta>
        )}

        <fieldset>
          <legend className="mb-2 font-semibold text-slate-800">Tipo de cadastro</legend>
          <div className="flex flex-col gap-3 sm:flex-row">
            {opcaoTipo("PF", "Pessoa física (CPF)")}
            {opcaoTipo("PJ", "Pessoa jurídica (CNPJ)")}
          </div>
        </fieldset>

        {tipo === "PJ" && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Campo
              rotulo="CNPJ"
              obrigatorio
              autoComplete="off"
              dica="Aceita o novo CNPJ com letras."
              erro={errors.cnpj?.message}
              {...register("cnpj", { onChange: comMascara("cnpj", mascararCnpj) })}
            />
            <Campo
              rotulo="Inscrição estadual"
              obrigatorio
              dica='Número ou "ISENTO".'
              erro={errors.inscricao_estadual?.message}
              {...register("inscricao_estadual")}
            />
            <Campo
              rotulo="Razão social"
              obrigatorio
              autoComplete="organization"
              className="sm:col-span-2"
              erro={errors.razao_social?.message}
              {...register("razao_social")}
            />
            <Campo
              rotulo="Nome fantasia"
              className="sm:col-span-2"
              erro={errors.nome_fantasia?.message}
              {...register("nome_fantasia")}
            />
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <Campo
            rotulo={tipo === "PJ" ? "Nome do responsável" : "Nome completo"}
            obrigatorio
            autoComplete="name"
            className="sm:col-span-2"
            erro={errors.nome?.message}
            {...register("nome")}
          />
          {tipo === "PF" && (
            <>
              <Campo
                rotulo="CPF"
                obrigatorio
                inputMode="numeric"
                autoComplete="off"
                erro={errors.cpf?.message}
                {...register("cpf", { onChange: comMascara("cpf", mascararCpf) })}
              />
              <Campo
                rotulo="Data de nascimento"
                type="date"
                obrigatorio
                autoComplete="bday"
                erro={errors.data_nascimento?.message}
                {...register("data_nascimento")}
              />
            </>
          )}
          <Campo
            rotulo="E-mail"
            type="email"
            obrigatorio
            autoComplete="email"
            erro={errors.email?.message}
            {...register("email")}
          />
          <Campo
            rotulo="Telefone / celular"
            type="tel"
            obrigatorio
            autoComplete="tel-national"
            erro={errors.telefone?.message}
            {...register("telefone", { onChange: comMascara("telefone", mascararTelefone) })}
          />
          <Campo
            rotulo="Senha"
            type="password"
            obrigatorio
            autoComplete="new-password"
            dica="Mínimo de 10 caracteres, com letras e números."
            erro={errors.senha?.message}
            {...register("senha")}
          />
          <Campo
            rotulo="Confirme a senha"
            type="password"
            obrigatorio
            autoComplete="new-password"
            erro={errors.confirmar_senha?.message}
            {...register("confirmar_senha")}
          />
        </div>

        <CaixaSelecao erro={errors.aceite_termos?.message} {...register("aceite_termos")}>
          Li e aceito os{" "}
          <Link
            to="/termos-de-uso"
            target="_blank"
            className="font-semibold text-primaria-600 underline"
          >
            Termos de Uso
          </Link>{" "}
          e a{" "}
          <Link
            to="/politica-de-privacidade"
            target="_blank"
            className="font-semibold text-primaria-600 underline"
          >
            Política de Privacidade
          </Link>{" "}
          (abrem em nova aba).
        </CaixaSelecao>

        <Botao type="submit" carregando={isSubmitting} className="w-full">
          Criar conta
        </Botao>
        <p className="text-center text-slate-700">
          Já tem conta?{" "}
          <Link to="/entrar" className="font-semibold text-primaria-600 underline">
            Entrar
          </Link>
        </p>
      </form>
    </CartaoFormulario>
  );
}
