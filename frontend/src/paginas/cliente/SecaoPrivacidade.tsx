import { zodResolver } from "@hookform/resolvers/zod";
import { startTransition, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router";
import { z } from "zod";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useSessao } from "../../contexto/SessaoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { minhaConta, URL_EXPORTAR_DADOS } from "../../servicos/minhaConta";
import { aplicarErrosApi } from "../../utilitarios/erros";

const esquema = z.object({
  senha: z.string().min(1, "Informe sua senha para confirmar."),
  ciente: z.boolean().refine((v) => v, "Confirme que entendeu que a exclusão é definitiva."),
});
type Dados = z.infer<typeof esquema>;

/** LGPD art. 18: acesso/portabilidade (exportar) e eliminação (excluir conta). */
export function SecaoPrivacidade() {
  useTituloPagina("Privacidade");
  const navegar = useNavigate();
  const { definirUsuario } = useSessao();
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: { senha: "", ciente: false },
  });

  const excluir = async ({ senha }: Dados) => {
    setErroGeral(null);
    try {
      await minhaConta.excluirConta(senha);
      // Navegação e limpeza da sessão na MESMA transição: são aplicadas juntas, senão a rota
      // protegida reagiria antes e mandaria para a tela de login.
      startTransition(() => {
        navegar("/", { replace: true, state: { contaExcluida: true } });
        definirUsuario(null);
      });
    } catch (erro) {
      setErroGeral(aplicarErrosApi(erro, setError, ["senha"]));
    }
  };

  return (
    <div className="space-y-8">
      <section aria-labelledby="titulo-exportar" className="rounded-xl bg-white p-6 shadow-sm">
        <h2 id="titulo-exportar" className="text-lg font-semibold text-slate-900">
          Baixar meus dados
        </h2>
        <p className="mt-2 text-slate-700">
          Receba um arquivo com todos os dados pessoais que guardamos sobre você (formato JSON).
        </p>
        <a
          href={URL_EXPORTAR_DADOS}
          download="meus-dados-elicibelts.json"
          className="mt-4 inline-block rounded-lg bg-primaria-600 px-5 py-2.5 font-semibold text-white hover:bg-primaria-700"
        >
          Baixar meus dados
        </a>
      </section>

      <section
        aria-labelledby="titulo-excluir"
        className="rounded-xl border-2 border-perigo-700 bg-white p-6 shadow-sm"
      >
        <h2 id="titulo-excluir" className="text-xl font-bold text-perigo-700">
          Excluir minha conta
        </h2>
        <p className="mt-2 text-slate-700">
          Seus dados pessoais serão anonimizados e você não poderá mais acessar esta conta. Notas
          fiscais de compras já realizadas são mantidas pelo prazo exigido em lei.
        </p>
        <form noValidate onSubmit={handleSubmit(excluir)} className="mt-4 max-w-md space-y-4">
          {erroGeral && (
            <Alerta tipo="erro" focar>
              {erroGeral}
            </Alerta>
          )}
          <Campo
            rotulo="Sua senha"
            type="password"
            autoComplete="current-password"
            obrigatorio
            erro={errors.senha?.message}
            {...register("senha")}
          />
          <CaixaSelecao erro={errors.ciente?.message} {...register("ciente")}>
            Entendo que a exclusão é definitiva.
          </CaixaSelecao>
          <Botao type="submit" variante="perigo" carregando={isSubmitting}>
            Excluir minha conta
          </Botao>
        </form>
      </section>
    </div>
  );
}
