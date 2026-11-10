interface PropsPaginacao {
  pagina: number;
  totalPaginas: number;
  total: number;
  aoMudar: (pagina: number) => void;
}

export function Paginacao({ pagina, totalPaginas, total, aoMudar }: PropsPaginacao) {
  return (
    <nav
      aria-label="Paginação"
      className="mt-4 flex flex-wrap items-center justify-between gap-3 text-slate-700"
    >
      <p>
        {total} registro(s) · página {pagina} de {totalPaginas}
      </p>
      <div className="flex gap-2">
        <button
          type="button"
          className="rounded-lg border border-slate-400 bg-white px-4 py-2 font-semibold disabled:opacity-50"
          disabled={pagina <= 1}
          onClick={() => aoMudar(pagina - 1)}
        >
          Anterior
        </button>
        <button
          type="button"
          className="rounded-lg border border-slate-400 bg-white px-4 py-2 font-semibold disabled:opacity-50"
          disabled={pagina >= totalPaginas}
          onClick={() => aoMudar(pagina + 1)}
        >
          Próxima
        </button>
      </div>
    </nav>
  );
}
