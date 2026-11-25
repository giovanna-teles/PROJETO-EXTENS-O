import { useTituloPagina } from "../../hooks/useTituloPagina";

/**
 * Créditos exigidos pelas licenças Creative Commons das fotos ilustrativas dos produtos
 * (lista completa em docs/creditos-imagens.md). Remova os itens quando trocar por fotos próprias.
 */
const CREDITOS = [
  ["Correias em V clássicas", "Optibelt Keilriemen.jpg", "Optibelt-GmbH", "CC BY-SA 3.0"],
  ["Correias em V estreitas", "Optibelt Kraftbänder.jpg", "Optibelt-GmbH", "CC BY-SA 3.0"],
  [
    "Correias em V dentadas",
    "02010 Belt drives market in Poland Roulunds.JPG",
    "Silar",
    "CC BY-SA 4.0",
  ],
  [
    "Correias Poly-V",
    "Keilrippenriemen Servopumpe Spannrollen VW T4 IMG 20160922 135213.jpg",
    "Hans Haase",
    "CC BY-SA 4.0",
  ],
  [
    "Correias sincronizadoras",
    "02010 Belt drives market in Poland Gates.JPG",
    "Silar",
    "CC BY-SA 4.0",
  ],
  ["Correias planas", "Forbo Movement Systems.jpg", "Webmaster Forbo", "CC BY-SA 3.0"],
  [
    "Correias variadoras",
    "02014 oryginalny pas wariatora kombajnu Claas.JPG",
    "Silar",
    "CC BY-SA 4.0",
  ],
  [
    "Correias em banda múltipla",
    "Multiple-V-belt drive 001.jpg",
    "Three-quarter-ten",
    "CC BY-SA 3.0",
  ],
  ["Correias agrícolas", "02010 Belt drives market in Poland Claas.JPG", "Silar", "CC BY-SA 4.0"],
  ["Correias hexagonais", "Keilriemen PKW.jpg", "Kolossos", "CC BY-SA 3.0"],
] as const;

const LICENCAS: Record<string, string> = {
  "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/deed.pt-br",
  "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br",
};

export function PaginaCreditosImagens() {
  useTituloPagina("Créditos das imagens");
  return (
    <article className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Créditos das imagens
      </h1>
      <p className="mt-3 text-slate-600">
        As fotos dos produtos são ilustrativas do tipo de correia e podem mostrar marcas diferentes
        da marca do produto. Elas vêm do Wikimedia Commons, sob licenças Creative Commons.
      </p>
      <div className="mt-8 overflow-x-auto rounded-xl bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Autores e licenças das fotos dos produtos</caption>
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th scope="col" className="px-4 py-3">
                Tipo de correia
              </th>
              <th scope="col" className="px-4 py-3">
                Foto original
              </th>
              <th scope="col" className="px-4 py-3">
                Autor
              </th>
              <th scope="col" className="px-4 py-3">
                Licença
              </th>
            </tr>
          </thead>
          <tbody>
            {CREDITOS.map(([tipo, arquivo, autor, licenca]) => (
              <tr key={tipo} className="border-t border-slate-200">
                <td className="px-4 py-3 font-medium text-slate-900">{tipo}</td>
                <td className="px-4 py-3">
                  <a
                    href={`https://commons.wikimedia.org/wiki/File:${encodeURIComponent(arquivo.replaceAll(" ", "_"))}`}
                    className="break-all text-primaria-700 underline"
                    rel="noopener noreferrer"
                    target="_blank"
                  >
                    {arquivo}
                    <span className="sr-only"> (abre em nova aba)</span>
                  </a>
                </td>
                <td className="px-4 py-3 text-slate-700">{autor}</td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <a
                    href={LICENCAS[licenca]}
                    className="text-primaria-700 underline"
                    rel="noopener noreferrer"
                    target="_blank"
                  >
                    {licenca}
                    <span className="sr-only"> (abre em nova aba)</span>
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  );
}
