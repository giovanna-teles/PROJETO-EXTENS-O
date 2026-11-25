import { useEffect } from "react";

/** Define o título da aba — o leitor de tela anuncia o título ao trocar de página (WCAG 2.4.2). */
export function useTituloPagina(titulo: string) {
  useEffect(() => {
    document.title = titulo ? `${titulo} | Elicibelts` : "Elicibelts";
  }, [titulo]);
}
