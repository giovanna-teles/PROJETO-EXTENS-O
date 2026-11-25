import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { useSessao } from "../../contexto/SessaoContexto";
import { autenticacao } from "../../servicos/autenticacao";
import { mensagemErro } from "../../utilitarios/erros";

const ABAS = [
  { para: "/minha-conta", rotulo: "Meus dados", fim: true },
  { para: "/minha-conta/pedidos", rotulo: "Pedidos", fim: false },
  { para: "/minha-conta/enderecos", rotulo: "Endereços", fim: false },
  { para: "/minha-conta/seguranca", rotulo: "Segurança", fim: false },
  { para: "/minha-conta/privacidade", rotulo: "Privacidade", fim: false },
] as const;

function AvisoConfirmacao() {
  const [estado, setEstado] = useState<{ tipo: "sucesso" | "erro"; texto: string } | null>(null);
  const [enviando, setEnviando] = useState(false);

  const reenviar = async () => {
    setEnviando(true);
    try {
      const resposta = await autenticacao.reenviarConfirmacao();
      setEstado({ tipo: "sucesso", texto: resposta.mensagem });
    } catch (erro) {
      setEstado({ tipo: "erro", texto: mensagemErro(erro) });
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="space-y-3">
      <Alerta tipo="aviso">
        <p>
          <strong>Confirme seu e-mail</strong> para poder realizar compras. Enviamos um link para a
          sua caixa de entrada.
        </p>
        <Botao variante="fantasma" className="mt-3" carregando={enviando} onClick={reenviar}>
          Reenviar link de confirmação
        </Botao>
      </Alerta>
      {estado && <Alerta tipo={estado.tipo}>{estado.texto}</Alerta>}
    </div>
  );
}

export function PaginaMinhaConta() {
  const { usuario } = useSessao();
  const local = useLocation();
  const cadastroRealizado = (local.state as { cadastroRealizado?: boolean } | null)
    ?.cadastroRealizado;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Minha conta
      </h1>
      <p className="mt-1 text-slate-700">Olá, {usuario?.nome.split(" ")[0]}!</p>

      <div className="mt-4 space-y-3">
        {cadastroRealizado && (
          <Alerta tipo="sucesso">Cadastro realizado com sucesso! Bem-vindo(a) à Elicibelts.</Alerta>
        )}
        {usuario && !usuario.email_confirmado && <AvisoConfirmacao />}
      </div>

      <nav aria-label="Seções da minha conta" className="mt-6 border-b border-slate-300">
        <ul className="-mb-px flex flex-wrap gap-1">
          {ABAS.map((aba) => (
            <li key={aba.para}>
              <NavLink
                to={aba.para}
                end={aba.fim}
                className={({ isActive }) =>
                  `block rounded-t-lg border-b-4 px-4 py-2 font-semibold ${
                    isActive
                      ? "border-primaria-600 text-primaria-700"
                      : "border-transparent text-slate-700 hover:text-primaria-700"
                  }`
                }
              >
                {aba.rotulo}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="mt-6">
        <Outlet />
      </div>
    </div>
  );
}
