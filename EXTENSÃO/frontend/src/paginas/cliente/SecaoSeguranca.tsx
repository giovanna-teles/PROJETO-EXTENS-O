import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Campo } from "../../componentes/formulario/Campo";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { autenticacao } from "../../servicos/autenticacao";
import { aplicarErrosApi } from "../../utilitarios/erros";
import { problemasSenha } from "../../utilitarios/validacao";

const esquema = z
  .object({
    senha_atual: z.string().min(1, "Informe a senha atual."),
    nova_senha: z.string(),
    confirmar_senha: z.string(),
  })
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

export function SecaoSeguranca() {
  useTituloPagina("Segurança");
  const [mensagem, setMensagem] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(
    null,
  );
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: { senha_atual: "", nova_senha: "", confirmar_senha: "" },
  });

  const enviar = async (dados: Dados) => {
    setMensagem(null);
    try {
      const resposta = await autenticacao.trocarSenha(dados.senha_atual, dados.nova_senha);
      reset();
      setMensagem({
        tipo: "sucesso",
        texto: `${resposta.mensagem} Outras sessões abertas foram encerradas.`,
      });
    } catch (erro) {
      const texto = aplicarErrosApi(erro, setError, ["senha_atual", "nova_senha"]);
      if (texto) setMensagem({ tipo: "erro", texto });
    }
  };

  return (
    <section aria-labelledby="titulo-seguranca" className="max-w-lg">
      <h2 id="titulo-seguranca" className="text-lg font-semibold text-slate-900">
        Trocar senha
      </h2>
      <form noValidate onSubmit={handleSubmit(enviar)} className="mt-4 space-y-4">
        {mensagem && (
          <Alerta tipo={mensagem.tipo} focar>
            {mensagem.texto}
          </Alerta>
        )}
        <Campo
          rotulo="Senha atual"
          type="password"
          autoComplete="current-password"
          obrigatorio
          erro={errors.senha_atual?.message}
          {...register("senha_atual")}
        />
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
        <Botao type="submit" carregando={isSubmitting}>
          Alterar senha
        </Botao>
      </form>
    </section>
  );
}
