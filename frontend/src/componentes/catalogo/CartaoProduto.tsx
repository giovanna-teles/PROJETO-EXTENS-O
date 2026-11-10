import { Link } from "react-router";

import type { ProdutoResumo } from "../../servicos/tiposCatalogo";
import { Disponibilidade } from "./Disponibilidade";
import { ImagemProduto } from "./ImagemProduto";
import { Preco, SeloPromocao } from "./Preco";

/** Cartão do produto. O link cobre o cartão todo, mas o leitor de tela lê só o nome. */
export function CartaoProduto({ produto }: { produto: ProdutoResumo }) {
  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-xl bg-white shadow-sm transition-shadow hover:shadow-md">
      <div className="relative">
        <ImagemProduto imagem={produto.imagem} nomeProduto={produto.nome} />
        {produto.em_promocao && (
          <span className="absolute top-2 left-2">
            <SeloPromocao />
          </span>
        )}
      </div>
      <div className="flex flex-1 flex-col gap-2 p-4">
        <p className="text-sm text-slate-600">
          {produto.marca} · {produto.categoria}
        </p>
        <h3 className="font-semibold text-primaria-900">
          <Link
            to={`/produto/${produto.slug}`}
            className="after:absolute after:inset-0 group-hover:underline"
          >
            {produto.nome}
          </Link>
        </h3>
        <p className="text-sm text-slate-600">Código: {produto.sku}</p>
        <div className="mt-auto space-y-1">
          <Preco
            precoVenda={produto.preco_venda_centavos}
            precoAtual={produto.preco_atual_centavos}
            emPromocao={produto.em_promocao}
          />
          <Disponibilidade quantidade={produto.estoque_disponivel} />
        </div>
      </div>
    </article>
  );
}

export function GradeProdutos({ produtos }: { produtos: ProdutoResumo[] }) {
  return (
    <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {produtos.map((produto) => (
        <li key={produto.id}>
          <CartaoProduto produto={produto} />
        </li>
      ))}
    </ul>
  );
}
