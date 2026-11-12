import { useEffect, useState } from "react";

/**
 * Narração da página (RNF-04 — "leitura e narração").
 *
 * Lê em voz alta o conteúdo principal (<main>) usando a Web Speech API do próprio navegador,
 * em português do Brasil. Complementa — não substitui — os leitores de tela (NVDA, VoiceOver).
 * Se o navegador não suportar a API, o botão não é exibido.
 */
export function BotaoOuvirPagina() {
  const suportado = typeof window !== "undefined" && "speechSynthesis" in window;
  const [falando, setFalando] = useState(false);

  useEffect(() => {
    // Interrompe a narração se o componente sair da tela.
    return () => {
      if (suportado) window.speechSynthesis.cancel();
    };
  }, [suportado]);

  if (!suportado) return null;

  const alternar = () => {
    if (falando) {
      window.speechSynthesis.cancel();
      setFalando(false);
      return;
    }
    const texto = document.getElementById("conteudo")?.innerText.trim();
    if (!texto) return;

    const fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";
    fala.rate = 1;
    fala.onend = () => setFalando(false);
    fala.onerror = () => setFalando(false);
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(fala);
    setFalando(true);
  };

  return (
    <button
      type="button"
      onClick={alternar}
      aria-pressed={falando}
      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-slate-900 aria-pressed:bg-primaria-50 aria-pressed:text-primaria-700"
    >
      <svg aria-hidden="true" viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none">
        <path
          d="M4 9v6h4l5 4V5L8 9H4zM16 8.5a5 5 0 010 7M18.5 6a8.5 8.5 0 010 12"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {falando ? "Parar leitura" : "Ouvir página"}
    </button>
  );
}
