import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Campo } from "../../componentes/formulario/Campo";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useSessao } from "../../contexto/SessaoContexto";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { minhaConta } from "../../servicos/minhaConta";
import type { PerfilCompleto } from "../../servicos/tipos";
import { aplicarErrosApi } from "../../utilitarios/erros";
import { formatarCnpj, formatarCpf, formatarTelefone } from "../../utilitarios/formatacao";
import { mascararTelefone } from "../../utilitarios/mascaras";
import { validarTelefone } from "../../utilitarios/validacao";

const esquema = z.object({
  nome: z.string().trim().min(3, "Informe o nome completo."),
  telefone: z.string().refine(validarTelefone, "Telefone inválido. Informe DDD + número."),
  data_nascimento: z.string(),
  razao_social: z.string(),
  nome_fantasia: z.string(),
  inscricao_estadual: z.string(),
});
type Dados = z.infer<typeof esquema>;
const CAMPOS = [
  "nome",
  "telefone",
  "data_nascimento",
  "razao_social",
  "nome_fantasia",
  "inscricao_estadual",
] as const;

function valoresIniciais(perfil: PerfilCompleto): Dados {
  return {
    nome: perfil.nome,
    telefone: formatarTelefone(perfil.telefone),
    data_nascimento: perfil.data_nascimento ?? "",
    razao_social: perfil.razao_social ?? "",
    nome_fantasia: perfil.nome_fantasia ?? "",
    inscricao_estadual: perfil.inscricao_estadual ?? "",
  };
}

export function SecaoDados() {
  useTituloPagina("Meus dados");
  const { recarregar: recarregarSessao } = useSessao();
  const { dados: perfil, erro, carregando } = useCarregar(minhaConta.obterPerfil, []);
  const [mensagem, setMensagem] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(
    null,
  );
  const {
    register,
    handleSubmit,
    reset,
    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({ resolver: zodResolver(esquema) });

  useEffect(() => {
    if (perfil) reset(valoresIniciais(perfil));
  }, [perfil, reset]);

  if (carregando) return <Carregando />;
  if (erro || !perfil) return <Alerta tipo="erro">{erro}</Alerta>;
  const ehPj = perfil.tipo_pessoa === "PJ";

  const enviar = async (dados: Dados) => {
    setMensagem(null);
    try {
      const atualizado = await minhaConta.atualizarPerfil(
        ehPj
          ? {
              nome: dados.nome,
              telefone: dados.telefone,
              razao_social: dados.razao_social,
              nome_fantasia: dados.nome_fantasia,
              inscricao_estadual: dados.inscricao_estadual,
            }
          : { nome: dados.nome, telefone: dados.telefone, data_nascimento: dados.data_nascimento },
      );
      reset(valoresIniciais(atualizado));
      await recarregarSessao();
      setMensagem({ tipo: "sucesso", texto: "Dados atualizados com sucesso." });
    } catch (falha) {
      const texto = aplicarErrosApi(falha, setError, CAMPOS);
      if (texto) setMensagem({ tipo: "erro", texto });
    }
  };

  return (
    <section aria-labelledby="titulo-dados">
      <h2 id="titulo-dados" className="text-lg font-semibold text-slate-900">
        Meus dados
      </h2>
      <dl className="mt-4 grid gap-3 rounded-xl bg-white p-5 shadow-sm sm:grid-cols-3">
        <div>
          <dt className="text-sm text-slate-600">E-mail</dt>
          <dd className="font-semibold break-all">{perfil.email}</dd>
        </div>
        <div>
          <dt className="text-sm text-slate-600">{ehPj ? "CNPJ" : "CPF"}</dt>
          <dd className="font-semibold">
            {ehPj ? formatarCnpj(perfil.cnpj ?? "") : formatarCpf(perfil.cpf ?? "")}
          </dd>
        </div>
        <div>
          <dt className="text-sm text-slate-600">Tipo</dt>
          <dd className="font-semibold">{ehPj ? "Pessoa jurídica" : "Pessoa física"}</dd>
        </div>
      </dl>
      <p className="mt-2 text-sm text-slate-600">
        Para alterar e-mail ou documento, entre em contato com o atendimento.
      </p>

      <form noValidate onSubmit={handleSubmit(enviar)} className="mt-6 space-y-4">
        {mensagem && (
          <Alerta tipo={mensagem.tipo} focar>
            {mensagem.texto}
          </Alerta>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo
            rotulo={ehPj ? "Nome do responsável" : "Nome completo"}
            obrigatorio
            autoComplete="name"
            erro={errors.nome?.message}
            {...register("nome")}
          />
          <Campo
            rotulo="Telefone / celular"
            type="tel"
            obrigatorio
            autoComplete="tel-national"
            erro={errors.telefone?.message}
            {...register("telefone", {
              onChange: (e: React.ChangeEvent<HTMLInputElement>) =>
                setValue("telefone", mascararTelefone(e.target.value)),
            })}
          />
          {ehPj ? (
            <>
              <Campo
                rotulo="Razão social"
                obrigatorio
                erro={errors.razao_social?.message}
                {...register("razao_social")}
              />
              <Campo
                rotulo="Nome fantasia"
                erro={errors.nome_fantasia?.message}
                {...register("nome_fantasia")}
              />
              <Campo
                rotulo="Inscrição estadual"
                obrigatorio
                dica='Número ou "ISENTO".'
                erro={errors.inscricao_estadual?.message}
                {...register("inscricao_estadual")}
              />
            </>
          ) : (
            <Campo
              rotulo="Data de nascimento"
              type="date"
              obrigatorio
              erro={errors.data_nascimento?.message}
              {...register("data_nascimento")}
            />
          )}
        </div>
        <Botao type="submit" carregando={isSubmitting}>
          Salvar alterações
        </Botao>
      </form>
    </section>
  );
}
