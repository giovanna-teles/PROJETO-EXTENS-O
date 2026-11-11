// Fontes servidas localmente (sem depender da internet). Apenas os subconjuntos latinos
// necessários para o português, para reduzir o peso da página.
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-ext-400.css";
import "@fontsource/poppins/latin-600.css";
import "@fontsource/poppins/latin-700.css";
import "./estilos/global.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";

import { App } from "./App";
import { ProvedorCarrinho } from "./contexto/CarrinhoContexto";
import { ProvedorSessao } from "./contexto/SessaoContexto";

const raiz = document.getElementById("raiz");
if (!raiz) {
  throw new Error("Elemento #raiz não encontrado no index.html");
}

createRoot(raiz).render(
  <StrictMode>
    <BrowserRouter>
      <ProvedorSessao>
        <ProvedorCarrinho>
          <App />
        </ProvedorCarrinho>
      </ProvedorSessao>
    </BrowserRouter>
  </StrictMode>,
);
