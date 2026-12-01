import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Building2, Inbox, MailPlus, Send } from "lucide-react";
import type { Sentido } from "@/core/api/correspondencia";
import CorrespondenciaFormModal from "./CorrespondenciaFormModal";
import CorrespondenciaListPage from "./CorrespondenciaListPage";

const hoy = () => {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d.toISOString();
};

/** Ventanilla Única: punto central de recepción y radicación para todos los canales. */
export default function CorrespondenciaVentanillaPage() {
  const navigate = useNavigate();
  const [sentido, setSentido] = useState<Sentido | null>(null);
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
            onClick={() => setSentido(s)}
            className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-[#3eafd4]"
          >
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#3eafd4]/10 text-[#0e7490]">
              <Icon className="h-5 w-5" />
            </span>
            <span>
              <span className="flex items-center gap-1.5 font-semibold text-slate-800">
                <MailPlus className="h-4 w-4" /> {label}
              </span>
              <span className="mt-0.5 block text-xs text-slate-500">{desc}</span>
            </span>
          </button>
        ))}
      </div>
      <CorrespondenciaListPage
        titulo="Radicadas hoy"
        preset={{ fecha_desde: hoy() }}
        puedeRadicar={false}
      />
      {sentido && (
        <CorrespondenciaFormModal
          defaultSentido={sentido}
          onClose={() => setSentido(null)}
          onCreated={(id) => navigate(`/correspondencia/${id}`)}
        />
      )}
    </div>
  );
}
