import { useEffect, useState } from "react";
import { Navigate, useParams } from "react-router-dom";
import { pqrsApi } from "@/core/api/pqrs";
import { formatApiError } from "@/core/api/errors";

/** Enlace antiguo/externo `/ventanilla/pqrs/:id` → detalle del radicado de esa solicitud. */
export default function PqrsRedirect() {
  const { id } = useParams();
  const [destino, setDestino] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const pqrsId = Number(id);
    if (!Number.isFinite(pqrsId)) {
      setError("Identificador de solicitud inválido.");
      return;
    }
    pqrsApi
      .get(pqrsId)
      .then((p) =>
        p.correspondencia_id
          ? setDestino(`/ventanilla/${p.correspondencia_id}`)
          : setError("La solicitud aún no tiene radicado oficial vinculado."),
      )
      .catch((e) => setError(formatApiError(e)));
  }, [id]);

  if (destino) return <Navigate to={destino} replace />;
  if (error)
    return (
      <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
    );
  return <div className="py-12 text-center text-slate-500">Abriendo solicitud…</div>;
}
