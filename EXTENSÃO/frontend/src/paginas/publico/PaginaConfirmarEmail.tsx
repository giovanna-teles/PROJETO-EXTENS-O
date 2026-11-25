import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { CartaoFormulario } from "../../componentes/layout/CartaoFormulario";
import { Alerta } from "../../componentes/ui/Alerta";
import { Carregando } from "../../componentes/ui/Carregando";
import { useSessao } from "../../contexto/SessaoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { autenticacao } from "../../servicos/autenticacao";
import { mensagemErro } from "../../utilitarios/erros";

type Estado = { tipo: "carregando" } | { tipo: "sucesso" } | { tipo: "erro"; mensagem: string };

export function PaginaConfirmarEmail() {
  useTituloPagina("Confirmação de e-mail");
  const [parametros] = useSearchParams();
  const { recarregar, usuario } = useSessao();
  const [estado, setEstado] = useState<Estado>({ tipo: "carregando" });
  // O token é de uso único: garante uma só chamada mesmo no modo estrito do React.
  const jaEnviado = useRef(false);

  useEffect(() => {
    if (jaEnviado.current) return;
    jaEnviado.current = true;
    const token = parametros.get("token");
    if (!token) {
      setEstado({
        tipo: "erro",
        mensagem: "Link inválido: o código de confirmação não foi encontrado.",
      });
      return;
    }
    autenticacao
      .confirmarEmail(token)
      .then(async () => {
        setEstado({ tipo: "sucesso" });
        await recarregar();
      })
      .catch((erro: unknown) => setEstado({ tipo: "erro", mensagem: mensagemErro(erro) }));
  }, [parametros, recarregar]);

  return (
    <CartaoFormulario titulo="Confirmação de e-mail">
      {estado.tipo === "carregando" && <Carregando texto="Confirmando seu e-mail…" />}
      {estado.tipo === "sucesso" && (
        <div className="space-y-4">
          <Alerta tipo="sucesso" focar>
            E-mail confirmado com sucesso! Sua conta está ativa.
          </Alerta>
          <Link
            to={usuario ? "/minha-conta" : "/entrar"}
            className="inline-block font-semibold text-primaria-600 underline"
          >
            {usuario ? "Ir para minha conta" : "Entrar"}
          </Link>
        </div>
      )}
      {estado.tipo === "erro" && (
        <div className="space-y-4">
          <Alerta tipo="erro" focar>
            {estado.mensagem}
          </Alerta>
          <p className="text-slate-700">
            Entre na sua conta e use a opção “Reenviar link de confirmação”.
          </p>
          <Link to="/entrar" className="inline-block font-semibold text-primaria-600 underline">
            Entrar
          </Link>
        </div>
      )}
    </CartaoFormulario>
  );
}
