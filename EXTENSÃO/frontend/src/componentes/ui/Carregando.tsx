export function Carregando({ texto = "Carregando…" }: { texto?: string }) {
  return (
    <p role="status" className="flex items-center gap-3 py-8 text-sm text-slate-600">
      <span
        aria-hidden="true"
        className="h-5 w-5 animate-spin rounded-full border-2 border-primaria-600/80 border-t-transparent"
      />
      {texto}
    </p>
  );
}
