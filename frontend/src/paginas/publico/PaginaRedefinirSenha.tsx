import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router";
import { z } from "zod";

import { Campo } from "../../componentes/formulario/Campo";
import { CartaoFormulario } from "../../componentes/layout/CartaoFormulario";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { autenticacao } from "../../servicos/autenticacao";
import { aplicarErrosApi } from "../../utilitarios/erros";
import { problemasSenha } from "../../utilitarios/validacao";

const esquema = z
  .object({ nova_senha: z.string(), confirmar_senha: z.string() })
  .superRefine((dados, ctx) => {
    const problema = problemasSenha(dados.nova_senha)[0];
    if (problema) ctx.addIssue({ code: "custom", path: ["nova_senha"], message: problema });
    if (dados.nova_senha !== dados.confirmar_senha)
      ctx.addIssue({
        code: "custom",
        path: ["confirmar_senha"],
        message: "As senhas não conferem.",
      });
  });
type Dados = z.infer<typeof esquema>;

export function PaginaRedefinirSenha() {
  useTituloPagina("Criar nova senha");
  const [parametros] = useSearchParams();
  const token = parametros.get("token") ?? "";
  const [concluido, setConcluido] = useState(false);
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: { nova_senha: "", confirmar_senha: "" },
  });

  const enviar = async (dados: Dados) => {
    setErroGeral(null);
    try {
      await autenticacao.redefinirSenha(token, dados.nova_senha);
      setConcluido(true);
    } catch (erro) {
      setErroGeral(aplicarErrosApi(erro, setError, ["nova_senha"]));
    }
  };

  if (!token) {
    return (
      <CartaoFormulario titulo="Criar nova senha">
        <Alerta tipo="erro">Link inválido. Solicite um novo link de redefinição.</Alerta>
        <Link
          to="/esqueci-senha"
          className="mt-4 inline-block font-semibold text-primaria-600 underline"
        >
          Solicitar novo link
        </Link>
      </CartaoFormulario>
    );
  }

  return (
    <CartaoFormulario titulo="Criar nova senha">
      {concluido ? (
        <div className="space-y-4">
          <Alerta tipo="sucesso" focar>
            Senha alterada! Por segurança, encerramos as sessões abertas. Entre com a nova senha.
          </Alerta>
          <Link to="/entrar" className="inline-block font-semibold text-primaria-600 underline">
            Entrar
          </Link>
        </div>
      ) : (
        <form noValidate onSubmit={handleSubmit(enviar)} className="space-y-4">
          {erroGeral && (
            <Alerta tipo="erro" focar>
              {erroGeral}{" "}
              <Link to="/esqueci-senha" className="font-semibold underline">
                Solicitar novo link
              </Link>
            </Alerta>
          )}
          <Campo
            rotulo="Nova senha"
            type="password"
            autoComplete="new-password"
            obrigatorio
            dica="Mínimo de 10 caracteres, com letras e números."
            erro={errors.nova_senha?.message}
            {...register("nova_senha")}
          />
          <Campo
            rotulo="Confirme a nova senha"
            type="password"
            autoComplete="new-password"
            obrigatorio
            erro={errors.confirmar_senha?.message}
            {...register("confirmar_senha")}
          />
          <Botao type="submit" carregando={isSubmitting} className="w-full">
            Salvar nova senha
          </Botao>
        </form>
      )}
    </CartaoFormulario>
  );
}
