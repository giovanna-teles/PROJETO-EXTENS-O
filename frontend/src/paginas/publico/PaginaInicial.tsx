import { Link, useLocation } from "react-router";

import { Alerta } from "../../componentes/ui/Alerta";
import { useTituloPagina } from "../../hooks/useTituloPagina";

const DIFERENCIAIS = [
  {
    titulo: "Correias para todo tipo de máquina",
    texto: "Em V, sincronizadoras, Poly-V, planas e mais — industriais, agrícolas e automotivas.",
  },
  {
    titulo: "Estoque real",
    texto: "Você só compra o que está disponível. Sem surpresas depois do pagamento.",
  },
  {
    titulo: "Envio para todo o Brasil",
    texto: "Calcule o frete pelo CEP e acompanhe seu pedido em cada etapa.",
  },
] as const;

export function PaginaInicial() {
  useTituloPagina("");
  const local = useLocation();
  const contaExcluida = (local.state as { contaExcluida?: boolean } | null)?.contaExcluida;

  return (
    <>
      {contaExcluida && (
        <div className="mx-auto max-w-7xl px-4 pt-6">
          <Alerta tipo="sucesso">
            Sua conta foi excluída e seus dados pessoais foram anonimizados.
          </Alerta>
        </div>
      )}
      <section
        aria-labelledby="titulo-destaque"
        className="bg-gradient-to-br from-primaria-600 to-primaria-900 text-white"
      >
        <div className="mx-auto max-w-7xl px-4 py-16 md:py-24">
          <h1 id="titulo-destaque" className="max-w-3xl text-3xl font-bold md:text-5xl">
            Correias para maquinário, com a medida certa para o seu equipamento
          </h1>
          <p className="mt-4 max-w-2xl text-lg text-primaria-100">
            Encontre sua correia pelo perfil, comprimento ou código do fabricante.
          </p>
          <Link
            to="/catalogo"
            className="mt-8 inline-block rounded-lg bg-secundaria-400 px-6 py-3 text-lg font-semibold text-slate-900 shadow hover:bg-secundaria-500"
          >
            Ver catálogo
          </Link>
        </div>
      </section>

      <section aria-labelledby="titulo-diferenciais" className="mx-auto max-w-7xl px-4 py-12">
        <h2 id="titulo-diferenciais" className="text-2xl font-bold text-primaria-900">
          Por que comprar na Elicibelts
        </h2>
        <ul className="mt-6 grid gap-6 md:grid-cols-3">
          {DIFERENCIAIS.map((item) => (
            <li
              key={item.titulo}
              className="rounded-xl border-t-4 border-sucesso-500 bg-white p-6 shadow-sm"
            >
              <h3 className="text-lg font-semibold text-primaria-700">{item.titulo}</h3>
              <p className="mt-2 text-slate-700">{item.texto}</p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
