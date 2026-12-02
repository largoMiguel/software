import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Building2, FileText, Inbox, Send } from "lucide-react";
import { primaryRole, useAuthStore } from "@/core/auth/store";
import type { Sentido } from "@/core/api/correspondencia";
import CorrespondenciaFormModal from "./CorrespondenciaFormModal";
import CorrespondenciaListPage from "./CorrespondenciaListPage";

/**
 * Ventanilla Única: punto central de recepción y radicación (todos los canales) y
 * bandeja única de comunicaciones — entradas, salidas, internas y solicitudes ciudadanas (PQRS).
 */
export default function CorrespondenciaVentanillaPage() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const esCiudadano = primaryRole(user) === "ciudadano";
  const [modal, setModal] = useState<Sentido | null>(null);
  const [eligiendoEntrada, setEligiendoEntrada] = useState(false);

  if (esCiudadano) {
    return (
      <div className="space-y-6">
        <button
          type="button"
          onClick={() => navigate("/ventanilla/pqrs/nueva")}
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
            onClick={() => (s === "entrada" ? setEligiendoEntrada(true) : setModal(s))}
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

      {eligiendoEntrada && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-24">
          <div className="w-full max-w-md space-y-3 rounded-xl bg-white p-5 shadow-xl">
            <h2 className="font-semibold text-[#111827]">¿Qué tipo de entrada va a radicar?</h2>
            <button
              type="button"
              className="flex w-full items-start gap-3 rounded-lg border border-slate-200 p-3 text-left hover:border-[#3eafd4]"
              onClick={() => {
                setEligiendoEntrada(false);
                navigate("/ventanilla/pqrs/nueva");
              }}
            >
              <FileText className="mt-0.5 h-5 w-5 text-[#0e7490]" />
              <span>
                <span className="block text-sm font-semibold text-slate-800">Solicitud ciudadana (PQRS)</span>
                <span className="block text-xs text-slate-500">
                  Petición, queja, reclamo, sugerencia, denuncia, consulta… Con datos del ciudadano, asignación y respuesta con
                  plazos de ley. Admite creación con IA a partir de texto o documentos.
                </span>
              </span>
            </button>
            <button
              type="button"
              className="flex w-full items-start gap-3 rounded-lg border border-slate-200 p-3 text-left hover:border-[#3eafd4]"
              onClick={() => {
                setEligiendoEntrada(false);
                setModal("entrada");
              }}
            >
              <Inbox className="mt-0.5 h-5 w-5 text-[#0e7490]" />
              <span>
                <span className="block text-sm font-semibold text-slate-800">Comunicación oficial recibida</span>
                <span className="block text-xs text-slate-500">
                  Oficios, circulares, requerimientos y demás comunicaciones institucionales.
                </span>
              </span>
            </button>
            <div className="flex justify-end">
              <button
                type="button"
                className="rounded-[0.3rem] border border-slate-200 px-4 py-2 text-sm text-slate-600"
                onClick={() => setEligiendoEntrada(false)}
              >
                Cancelar
              </button>
            </div>
          </div>
        </div>
      )}

      {modal && (
        <CorrespondenciaFormModal
          defaultSentido={modal}
          onClose={() => setModal(null)}
          onCreated={(id) => {
            setModal(null);
            navigate(`/ventanilla/${id}`);
          }}
        />
      )}
    </div>
  );
}
