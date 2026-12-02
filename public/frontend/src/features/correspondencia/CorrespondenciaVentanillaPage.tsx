import { useNavigate } from "react-router-dom";
import { Building2, FileText, Inbox, Send } from "lucide-react";
import { primaryRole, useAuthStore } from "@/core/auth/store";
import type { Sentido } from "@/core/api/correspondencia";
import CorrespondenciaListPage from "./CorrespondenciaListPage";

/**
 * Ventanilla Única: punto central de recepción y radicación (todos los canales) y
 * bandeja única de comunicaciones — entradas, salidas, internas y solicitudes ciudadanas (PQRS).
 */
export default function CorrespondenciaVentanillaPage() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const esCiudadano = primaryRole(user) === "ciudadano";

  if (esCiudadano) {
    return (
      <div className="space-y-6">
        <button
          type="button"
          onClick={() => navigate("/ventanilla/radicar")}
          className="inline-flex items-center gap-2 rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white hover:bg-[#2d9bbf]"
        >
          <FileText className="h-4 w-4" /> Nueva solicitud (PQRS)
        </button>
        <CorrespondenciaListPage titulo="Mis solicitudes" mostrarSla={false} />
      </div>
    );
  }

  const opciones: { s: Sentido; label: string; desc: string; icon: typeof Inbox }[] = [
    { s: "entrada", label: "Radicar entrada", desc: "Presencial, físico, correo, portal, verbal u otro canal", icon: Inbox },
    { s: "salida", label: "Radicar salida", desc: "Documento firmado dirigido a un tercero", icon: Send },
    { s: "interna", label: "Radicar interna", desc: "Entre dependencias (código de dependencia)", icon: Building2 },
  ];

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-3">
        {opciones.map(({ s, label, desc, icon: Icon }) => (
          <button
            key={s}
            type="button"
            onClick={() => navigate(`/ventanilla/radicar?sentido=${s}`)}
            className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-[#3eafd4]"
          >
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#3eafd4]/10 text-[#0e7490]">
              <Icon className="h-5 w-5" />
            </span>
            <span>
              <span className="block font-semibold text-slate-800">{label}</span>
              <span className="mt-0.5 block text-xs text-slate-500">{desc}</span>
            </span>
          </button>
        ))}
      </div>

      <CorrespondenciaListPage conChips />

    </div>
  );
}
