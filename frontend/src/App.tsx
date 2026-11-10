import { Route, Routes } from "react-router";

import { LayoutPrincipal } from "./componentes/layout/LayoutPrincipal";
import { PaginaEmConstrucao } from "./paginas/publico/PaginaEmConstrucao";
import { PaginaInicial } from "./paginas/publico/PaginaInicial";
import { PaginaNaoEncontrada } from "./paginas/publico/PaginaNaoEncontrada";

export function App() {
  return (
    <Routes>
      <Route element={<LayoutPrincipal />}>
        <Route index element={<PaginaInicial />} />
        {/* Telas das próximas etapas — substituídas conforme forem implementadas. */}
        <Route path="catalogo" element={<PaginaEmConstrucao titulo="Catálogo" />} />
        <Route path="entrar" element={<PaginaEmConstrucao titulo="Entrar" />} />
        <Route path="*" element={<PaginaNaoEncontrada />} />
      </Route>
    </Routes>
  );
}
