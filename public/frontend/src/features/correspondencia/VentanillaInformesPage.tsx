import { lazy, Suspense } from "react";
import { canAccessModuleRoute } from "@/core/auth/routes";
import { useAuthStore } from "@/core/auth/store";
import CorrespondenciaInformesPage from "./CorrespondenciaInformesPage";

const PQRSInformesPage = lazy(() => import("@/features/pqrs/PQRSInformesPage"));

/** Informes: exportación del listado (Excel/PDF) e informes PDF con IA de solicitudes ciudadanas. */
export default function VentanillaInformesPage() {
  const user = useAuthStore((s) => s.user);
  const verInformesPqrs = canAccessModuleRoute(user, "reports_pdf");
  return (
    <div className="space-y-10">
      <section className="space-y-4">
        <h2 className="text-base font-semibold text-slate-800">Exportar radicados</h2>
        <CorrespondenciaInformesPage />
      </section>
      {verInformesPqrs && (
        <section className="space-y-4">
          <h2 className="text-base font-semibold text-slate-800">Informes de solicitudes ciudadanas (PQRS)</h2>
          <Suspense fallback={<div className="py-8 text-center text-slate-500">Cargando…</div>}>
            <PQRSInformesPage />
          </Suspense>
        </section>
      )}
    </div>
  );
}
