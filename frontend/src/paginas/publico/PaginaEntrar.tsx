import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router";
import { z } from "zod";

import { Campo } from "../../componentes/formulario/Campo";
import { CartaoFormulario } from "../../componentes/layout/CartaoFormulario";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useSessao } from "../../contexto/SessaoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { destinoSeguro } from "../../rotas/RotaProtegida";
import { autenticacao } from "../../servicos/autenticacao";
import { mensagemErro } from "../../utilitarios/erros";

const esquema = z.object({
  email: z.email("Informe um e-mail válido."),
  senha: z.string().min(1, "Informe sua senha."),
  codigo_2fa: z.string(),
});
type Dados = z.infer<typeof esquema>;

export function PaginaEntrar() {
  useTituloPagina("Entrar");
  const navegar = useNavigate();
  const [parametros] = useSearchParams();
  const { definirUsuario } = useSessao();
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const [exigir2fa, setExigir2fa] = useState(false);

  const [geradorDisponivel, setGeradorDisponivel] = useState(false);
  const [gerando, setGerando] = useState(false);
  const [avisoCodigo, setAvisoCodigo] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setFocus,
    setValue,
    getValues,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: { email: "", senha: "", codigo_2fa: "" },
  });

  // Leva o foco ao campo do código 2FA assim que ele aparece — e só depois que o envio
  // terminou (durante o envio o botão fica desabilitado e o navegador tira o foco dele).
  const focarCodigo = useRef(false);
  useEffect(() => {
    if (exigir2fa && !isSubmitting && focarCodigo.current) {
      focarCodigo.current = false;
      setFocus("codigo_2fa");
    }
  }, [exigir2fa, isSubmitting, setFocus]);

  // Ambiente de teste: o servidor só diz "disponível" se o gerador estiver ligado no .env,
  // fora de produção e com o acesso feito do próprio computador.
  useEffect(() => {
    if (!exigir2fa) return;
    autenticacao
      .gerador2faDisponivel()
      .then((r) => setGeradorDisponivel(r.disponivel))
      .catch(() => setGeradorDisponivel(false));
  }, [exigir2fa]);

  const gerarCodigo = async () => {
    setErroGeral(null);
    setGerando(true);
    try {
      const { email, senha } = getValues();
      const r = await autenticacao.gerarCodigo2faTeste({ email, senha });
      setValue("codigo_2fa", r.codigo, { shouldValidate: true });
      setAvisoCodigo(`Código gerado e preenchido (vale por ${r.valido_por_segundos} s).`);
    } catch (erro) {
      setErroGeral(mensagemErro(erro));
    } finally {
      setGerando(false);
    }
  };

  const enviar = async (dados: Dados) => {
    setErroGeral(null);
    try {
      const resposta = await autenticacao.entrar({
        email: dados.email,
        senha: dados.senha,
        ...(exigir2fa ? { codigo_2fa: dados.codigo_2fa } : {}),
      });
      if (resposta.requer_2fa) {
        focarCodigo.current = true;
        setExigir2fa(true);
        return;
      }
      if (resposta.usuario) {
        definirUsuario(resposta.usuario);
        navegar(destinoSeguro(parametros.get("voltar"), resposta.usuario.perfil), {
          replace: true,
        });
      }
    } catch (erro) {
      setErroGeral(mensagemErro(erro));
    }
  };

  return (
    <CartaoFormulario
      titulo="Entrar"
      subtitulo="Acesse sua conta para comprar e acompanhar pedidos."
    >
      <form noValidate onSubmit={handleSubmit(enviar)} className="space-y-4">
        {erroGeral && (
          <Alerta tipo="erro" focar>
            {erroGeral}
          </Alerta>
        )}
        <Campo
          rotulo="E-mail"
          type="email"
          autoComplete="email"
          obrigatorio
          readOnly={exigir2fa}
          erro={errors.email?.message}
          {...register("email")}
        />
        <Campo
          rotulo="Senha"
          type="password"
          autoComplete="current-password"
          obrigatorio
          readOnly={exigir2fa}
          erro={errors.senha?.message}
          {...register("senha")}
        />
        {exigir2fa && (
          <>
            <Alerta tipo="info">
              Verificação em duas etapas: digite o código de 6 dígitos do seu aplicativo
              autenticador (ou um código de recuperação).
            </Alerta>
            <Campo
              rotulo="Código de verificação"
              inputMode="numeric"
              autoComplete="one-time-code"
              obrigatorio
              erro={errors.codigo_2fa?.message}
              {...register("codigo_2fa")}
            />
            {geradorDisponivel && (
              <div className="rounded-lg border border-dashed border-amber-300 bg-amber-50 p-3">
                <p className="text-xs font-semibold tracking-wider text-amber-900 uppercase">
                  Ambiente de teste
                </p>
                <p className="mt-1 text-sm text-slate-800">
                  Sem o celular por perto? Gere o código aqui mesmo.
                </p>
                <Botao
                  variante="fantasma"
                  carregando={gerando}
                  onClick={gerarCodigo}
                  className="mt-2 w-full"
                >
                  Gerar código de teste
                </Botao>
                {avisoCodigo && (
                  <p role="status" className="mt-2 text-sm text-green-800">
                    {avisoCodigo}
                  </p>
                )}
              </div>
            )}
          </>
        )}
        <Botao type="submit" carregando={isSubmitting} className="w-full">
          {exigir2fa ? "Verificar e entrar" : "Entrar"}
        </Botao>
      </form>
      <div className="mt-6 flex flex-col gap-2 text-center">
        <Link to="/esqueci-senha" className="font-semibold text-primaria-600 underline">
          Esqueci minha senha
        </Link>
        <p className="text-slate-700">
          Ainda não tem conta?{" "}
          <Link to="/cadastro" className="font-semibold text-primaria-600 underline">
            Cadastre-se
          </Link>
        </p>
      </div>
    </CartaoFormulario>
  );
}
