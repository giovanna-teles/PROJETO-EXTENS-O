import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router";
import { z } from "zod";

import { Campo } from "../../componentes/formulario/Campo";
import { CartaoFormulario } from "../../componentes/layout/CartaoFormulario";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { autenticacao } from "../../servicos/autenticacao";
import { mensagemErro } from "../../utilitarios/erros";

const esquema = z.object({ email: z.email("Informe um e-mail válido.") });
type Dados = z.infer<typeof esquema>;

export function PaginaEsqueciSenha() {
  useTituloPagina("Esqueci minha senha");
  const [mensagem, setMensagem] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(
    null,
  );
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({ resolver: zodResolver(esquema), defaultValues: { email: "" } });

  const enviar = async ({ email }: Dados) => {
    try {
      const resposta = await autenticacao.esqueciSenha(email);
      setMensagem({ tipo: "sucesso", texto: resposta.mensagem });
    } catch (erro) {
      setMensagem({ tipo: "erro", texto: mensagemErro(erro) });
    }
  };

  return (
    <CartaoFormulario
      titulo="Esqueci minha senha"
      subtitulo="Informe seu e-mail. Se ele estiver cadastrado, enviaremos um link para criar uma nova senha."
    >
      <form noValidate onSubmit={handleSubmit(enviar)} className="space-y-4">
        {mensagem && (
          <Alerta tipo={mensagem.tipo} focar>
            {mensagem.texto}
          </Alerta>
        )}
        <Campo
          rotulo="E-mail"
          type="email"
          autoComplete="email"
          obrigatorio
          erro={errors.email?.message}
          {...register("email")}
        />
        <Botao type="submit" carregando={isSubmitting} className="w-full">
          Enviar link
        </Botao>
      </form>
      <Link to="/entrar" className="mt-6 inline-block font-semibold text-primaria-600 underline">
        Voltar para o login
      </Link>
    </CartaoFormulario>
  );
}
