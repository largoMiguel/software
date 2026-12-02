import { lazy, Suspense } from "react";
import CorrespondenciaDashboard from "./CorrespondenciaDashboard";

const PQRSDashboard = lazy(() => import("@/features/pqrs/PQRSDashboard"));

/** Resumen: indicadores de radicación + indicadores de solicitudes ciudadanas (PQRS). */
export default function VentanillaResumenPage() {
  return (
    <div className="space-y-10">
      <section className="space-y-4">
        <h2 className="text-base font-semibold text-slate-800">Radicación y trámite</h2>
        <CorrespondenciaDashboard />
      </section>
      <section className="space-y-4">
        <h2 className="text-base font-semibold text-slate-800">Solicitudes ciudadanas (PQRS)</h2>
        <Suspense fallback={<div className="py-8 text-center text-slate-500">Cargando…</div>}>
          <PQRSDashboard />
        </Suspense>
      </section>
    </div>
  );
}
