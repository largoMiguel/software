import { useEffect, useState } from "react";
import { gestionDocumentalApi, type CandidatoRetencion, type Disposicion } from "@/core/api/gestionDocumental";
import { formatApiError } from "@/core/api/errors";
import { useGdHeaderActions } from "./GdHeaderActionsContext";
import { GdBadge, GdCard, GdLoading, btnPrimary, btnSecondary, inputClass } from "./components/GdUi";

const ESTADO_LABEL: Record<string, string> = {
  preparada: "Preparada",
  publicada: "Publicada para observaciones",
  suspendida: "Suspendida",
  aprobada_comite: "Aprobada por el Comité",
  acta_firmada: "Acta firmada",
};

/** Flujo administrativo de disposición final (CT / S / E). No elimina documentos. */
export default function GdDisposicionPage() {
  const { setHeaderActions } = useGdHeaderActions();
  const [items, setItems] = useState<Disposicion[]>([]);
  const [candidatos, setCandidatos] = useState<CandidatoRetencion[]>([]);
  const [sel, setSel] = useState<number[]>([]);
  const [tipo, setTipo] = useState("E");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [campos, setCampos] = useState<Record<number, Record<string, string>>>({});

  function load() {
    setLoading(true);
    Promise.all([
      gestionDocumentalApi.disposiciones.list(),
      gestionDocumentalApi.candidatos().catch(() => ({ candidatos: [], total: 0 })),
    ])
      .then(([d, c]) => {
        setItems(d);
        setCandidatos(c.candidatos.filter((x) => x.accion_sugerida === "disposicion_final" || x.etapa === "central"));
      })
      .catch((e) => setError(formatApiError(e)))
      .finally(() => setLoading(false));
  }
  useEffect(load, []);
  useEffect(() => {
    setHeaderActions(null);
    return () => setHeaderActions(null);
  }, [setHeaderActions]);

  const f = (id: number, k: string) => campos[id]?.[k] ?? "";
  const setF = (id: number, k: string, v: string) => setCampos((c) => ({ ...c, [id]: { ...c[id], [k]: v } }));

  async function act(fn: () => Promise<unknown>) {
    try {
      await fn();
      setError(null);
      load();
    } catch (e) {
      setError(formatApiError(e));
    }
  }

  if (loading) return <GdLoading />;

  return (
    <div className="space-y-4">
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
        Registro del procedimiento (CT conservación total · S selección · E eliminación). La microfilmación o digitalización es
        una técnica de reproducción, no una autorización para eliminar originales. <strong>No se ejecuta borrado definitivo.</strong>
      </div>

      <GdCard title="Preparar disposición final">
        <div className="space-y-2 text-sm">
          {candidatos.map((c) => (
            <label key={c.id} className="flex items-center gap-2">
              <input type="checkbox" checked={sel.includes(c.id)} onChange={() => setSel((s) => (s.includes(c.id) ? s.filter((x) => x !== c.id) : [...s, c.id]))} />
              {c.codigo} — {c.titulo} · {c.disposicion_final} · retención cumplida {c.fecha_elegibilidad_disposicion}
            </label>
          ))}
          {candidatos.length === 0 && <p className="text-slate-500">Sin expedientes con retención en archivo central cumplida.</p>}
          {sel.length > 0 && (
            <div className="flex items-center gap-2 pt-2">
              <select className={`${inputClass} max-w-[14rem]`} value={tipo} onChange={(e) => setTipo(e.target.value)}>
                <option value="CT">Conservación total</option>
                <option value="S">Selección</option>
                <option value="E">Eliminación</option>
              </select>
              <button className={btnPrimary} onClick={() => void act(() => gestionDocumentalApi.disposiciones.create({ disposicion_final: tipo, expediente_ids: sel }).then(() => setSel([])))}>
                Preparar registro
              </button>
            </div>
          )}
        </div>
      </GdCard>

      {items.map((d) => (
        <GdCard key={d.id} title={`${d.disposicion_label} · #${d.id}`} actions={<GdBadge tone={d.estado === "acta_firmada" ? "success" : "warning"}>{ESTADO_LABEL[d.estado] ?? d.estado}</GdBadge>}>
          <div className="space-y-3 text-sm">
            {d.fecha_publicacion_inicio && (
              <div>Publicación: {d.fecha_publicacion_inicio} → {d.fecha_publicacion_fin} (60 días hábiles)</div>
            )}
            {d.disposicion_final === "E" && d.estado === "preparada" && (
              <div className="grid gap-2 sm:grid-cols-4">
                <input className={inputClass} placeholder="Inscripción RUSD" value={f(d.id, "rusd") || d.codigo_rusd} onChange={(e) => setF(d.id, "rusd", e.target.value)} />
                <label className="text-xs text-slate-600">
                  Inventario documental
                  <input type="file" onChange={(e) => e.target.files?.[0] && void act(() => gestionDocumentalApi.disposiciones.inventario(d.id, e.target.files![0]))} />
                </label>
                <button className={btnPrimary} onClick={() => void act(() => gestionDocumentalApi.disposiciones.publicar(d.id, { codigo_rusd: f(d.id, "rusd") || d.codigo_rusd }))}>
                  Publicar (60 días hábiles)
                </button>
              </div>
            )}
            {d.estado === "publicada" && (
              <div className="space-y-2">
                <div className="grid gap-2 sm:grid-cols-3">
                  <input className={inputClass} placeholder="Observación ciudadana" value={f(d.id, "obs")} onChange={(e) => setF(d.id, "obs", e.target.value)} />
                  <button className={btnSecondary} onClick={() => void act(() => gestionDocumentalApi.disposiciones.observacion(d.id, { texto: f(d.id, "obs") }))}>Registrar observación</button>
                  <input className={inputClass} placeholder="Concepto técnico" value={f(d.id, "con")} onChange={(e) => setF(d.id, "con", e.target.value)} />
                  <button className={btnSecondary} onClick={() => void act(() => gestionDocumentalApi.disposiciones.concepto(d.id, { entidad: "AGN/CTA", texto: f(d.id, "con") }))}>Registrar concepto</button>
                </div>
                {d.observaciones_ciudadanas.map((o, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs">
                    <span className={o.resuelta ? "text-emerald-700" : "text-amber-700"}>{o.resuelta ? "Resuelta" : "Pendiente"}</span> {o.texto}
                    {!o.resuelta && (
                      <button className="text-[#0e7490] hover:underline" onClick={() => void act(() => gestionDocumentalApi.disposiciones.observacion(d.id, { resolver: i, respuesta: "Atendida" }))}>marcar resuelta</button>
                    )}
                  </div>
                ))}
                <div className="flex gap-2">
                  <input className={inputClass} placeholder="Motivo de suspensión" value={f(d.id, "sus")} onChange={(e) => setF(d.id, "sus", e.target.value)} />
                  <button className={btnSecondary} onClick={() => void act(() => gestionDocumentalApi.disposiciones.suspender(d.id, f(d.id, "sus")))}>Suspender</button>
                </div>
              </div>
            )}
            {(d.estado === "publicada" || (d.disposicion_final !== "E" && d.estado === "preparada")) && (
              <div className="grid gap-2 sm:grid-cols-3">
                <input className={inputClass} placeholder="Acta del Comité Institucional de Gestión y Desempeño" value={f(d.id, "acta")} onChange={(e) => setF(d.id, "acta", e.target.value)} />
                <button className={btnPrimary} onClick={() => void act(() => gestionDocumentalApi.disposiciones.aprobarComite(d.id, { acta: f(d.id, "acta") }))}>Registrar aprobación del Comité</button>
              </div>
            )}
            {d.estado === "aprobada_comite" && (
              <label className="block text-xs text-slate-600">
                Acta firmada por presidente y secretario técnico del Comité (se conserva permanentemente)
                <input type="file" onChange={(e) => e.target.files?.[0] && void act(() => gestionDocumentalApi.disposiciones.actaFirmada(d.id, e.target.files![0]))} />
              </label>
            )}
            {d.estado === "suspendida" && <div className="text-amber-700">Suspendida: {d.suspendida_motivo}</div>}
          </div>
        </GdCard>
      ))}
    </div>
  );
}
