import { useEffect, useState } from "react";
import {
  gestionDocumentalApi,
  type CandidatoRetencion,
  type PlanTransferencia,
  type Transferencia,
} from "@/core/api/gestionDocumental";
import { formatApiError } from "@/core/api/errors";
import { useGdHeaderActions } from "./GdHeaderActionsContext";
import { GdBadge, GdCard, GdLoading, btnPrimary, btnSecondary, inputClass } from "./components/GdUi";

export default function GdTransferenciasPage() {
  const { setHeaderActions } = useGdHeaderActions();
  const [items, setItems] = useState<Transferencia[]>([]);
  const [candidatos, setCandidatos] = useState<CandidatoRetencion[]>([]);
  const [planes, setPlanes] = useState<PlanTransferencia[]>([]);
  const [sel, setSel] = useState<number[]>([]);
  const [datos, setDatos] = useState({ acta: "", entregado_por: "", recibido_por: "" });
  const [anioPlan, setAnioPlan] = useState(String(new Date().getFullYear() + 1));
  const [verif, setVerif] = useState<Record<number, string[]>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function load() {
    setLoading(true);
    Promise.all([
      gestionDocumentalApi.transferencias.list({ page: 1, page_size: 50 }),
      gestionDocumentalApi.candidatos().catch(() => ({ candidatos: [], total: 0 })),
      gestionDocumentalApi.planTransferencias.list().catch(() => []),
    ])
      .then(([t, c, p]) => {
        setItems(t.results);
        setCandidatos(c.candidatos.filter((x) => x.accion_sugerida.startsWith("transferencia")));
        setPlanes(p);
      })
      .catch((err) => setError(formatApiError(err)))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    setHeaderActions(null);
    return () => setHeaderActions(null);
  }, [setHeaderActions]);

  async function crear(tipo: "primaria" | "secundaria") {
    try {
      await gestionDocumentalApi.transferencias.create({ tipo, ...datos, expediente_ids: sel });
      setSel([]);
      load();
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  async function validar(id: number) {
    try {
      const r = await gestionDocumentalApi.transferencias.validar(id);
      setVerif((v) => ({ ...v, [id]: r.errores }));
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  async function ejecutar(id: number) {
    if (!confirm("¿Ejecutar transferencia? Cambiará la etapa archivística de los expedientes.")) return;
    try {
      await gestionDocumentalApi.transferencias.ejecutar(id);
      load();
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  async function subirActa(id: number, file: File | undefined) {
    if (!file) return;
    try {
      await gestionDocumentalApi.transferencias.subirActa(id, file);
      load();
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  async function crearPlan() {
    try {
      await gestionDocumentalApi.planTransferencias.create({ anio: Number(anioPlan), expediente_ids: sel });
      setSel([]);
      load();
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  if (loading) return <GdLoading />;
  const primarias = candidatos.filter((c) => c.accion_sugerida === "transferencia_primaria");

  return (
    <div className="space-y-4">
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
        <strong>Primaria:</strong> archivo de gestión → central. <strong>Secundaria:</strong> central → histórico.
        Solo se transfieren expedientes <strong>cerrados</strong>, con retención cumplida, índice firmado y acta de entrega.
        El vencimiento de la retención no autoriza eliminar.
      </div>

      <GdCard title="Expedientes con retención cumplida">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <th className="py-2 pr-2" />
                <th className="py-2 pr-4">Expediente</th>
                <th className="py-2 pr-4">Etapa</th>
                <th className="py-2 pr-4">Cierre</th>
                <th className="py-2 pr-4">Elegible transferencia</th>
                <th className="py-2">Acción sugerida</th>
              </tr>
            </thead>
            <tbody>
              {candidatos.map((c) => (
                <tr key={c.id} className="border-b border-slate-100">
                  <td className="py-2 pr-2">
                    <input
                      type="checkbox"
                      checked={sel.includes(c.id)}
                      onChange={() => setSel((s) => (s.includes(c.id) ? s.filter((x) => x !== c.id) : [...s, c.id]))}
                    />
                  </td>
                  <td className="py-2 pr-4">{c.codigo} — {c.titulo}</td>
                  <td className="py-2 pr-4">{c.etapa}</td>
                  <td className="py-2 pr-4">{c.fecha_cierre}</td>
                  <td className="py-2 pr-4">{c.fecha_elegibilidad_transferencia}</td>
                  <td className="py-2">{c.accion_sugerida.replace(/_/g, " ")}</td>
                </tr>
              ))}
              {candidatos.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-slate-500">Sin expedientes elegibles.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {sel.length > 0 && (
          <div className="mt-4 grid gap-3 sm:grid-cols-4">
            <input className={inputClass} placeholder="N.º de acta" value={datos.acta} onChange={(e) => setDatos({ ...datos, acta: e.target.value })} />
            <input className={inputClass} placeholder="Entrega (responsable)" value={datos.entregado_por} onChange={(e) => setDatos({ ...datos, entregado_por: e.target.value })} />
            <input className={inputClass} placeholder="Recibe (responsable)" value={datos.recibido_por} onChange={(e) => setDatos({ ...datos, recibido_por: e.target.value })} />
            <div className="flex gap-2">
              <button className={btnPrimary} onClick={() => void crear(primarias.some((p) => sel.includes(p.id)) ? "primaria" : "secundaria")}>
                Crear transferencia
              </button>
            </div>
            <div className="flex items-center gap-2 sm:col-span-4">
              <input className={`${inputClass} max-w-[8rem]`} value={anioPlan} onChange={(e) => setAnioPlan(e.target.value)} />
              <button className={btnSecondary} onClick={() => void crearPlan()}>
                Incluir en plan anual de transferencias
              </button>
            </div>
          </div>
        )}
      </GdCard>

      <GdCard title="Transferencias documentales">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">Tipo</th>
                <th className="py-2 pr-4">Estado</th>
                <th className="py-2 pr-4">Expedientes</th>
                <th className="py-2 pr-4">Acta</th>
                <th className="py-2 pr-4">Entrega / recibe</th>
                <th className="py-2">Acción</th>
              </tr>
            </thead>
            <tbody>
              {items.map((t) => (
                <tr key={t.id} className="border-b border-slate-100 align-top">
                  <td className="py-2 pr-4">{t.tipo_label}</td>
                  <td className="py-2 pr-4">
                    <GdBadge tone={t.estado === "ejecutada" ? "success" : "warning"}>{t.estado_label}</GdBadge>
                  </td>
                  <td className="py-2 pr-4">{t.expedientes_count}</td>
                  <td className="py-2 pr-4">
                    {t.acta || "—"}
                    {t.nombre_acta && <div className="text-xs text-slate-500">{t.nombre_acta}</div>}
                  </td>
                  <td className="py-2 pr-4 text-xs">{t.entregado_por || "—"} / {t.recibido_por || "—"}</td>
                  <td className="py-2">
                    {t.estado === "borrador" && (
                      <div className="flex flex-col gap-1.5">
                        <label className="cursor-pointer text-xs text-[#0e7490] hover:underline">
                          Cargar acta firmada
                          <input type="file" className="hidden" onChange={(e) => void subirActa(t.id, e.target.files?.[0])} />
                        </label>
                        <button type="button" className="text-left text-xs text-[#0e7490] hover:underline" onClick={() => void validar(t.id)}>
                          Validar requisitos
                        </button>
                        {verif[t.id] && (
                          <ul className="list-disc pl-4 text-xs text-amber-800">
                            {verif[t.id].length === 0 ? <li className="text-emerald-700">Cumple todos los requisitos</li> : verif[t.id].map((e) => <li key={e}>{e}</li>)}
                          </ul>
                        )}
                        <button type="button" className={btnPrimary} onClick={() => void ejecutar(t.id)}>
                          Ejecutar
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-500">No hay transferencias registradas.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </GdCard>

      <GdCard title="Plan anual de transferencias">
        <ul className="space-y-1 text-sm">
          {planes.map((p) => (
            <li key={p.id}>
              <strong>{p.anio}</strong> — {p.expedientes_count} expediente(s) {p.notas && `· ${p.notas}`}
            </li>
          ))}
          {planes.length === 0 && <li className="text-slate-500">Sin planes registrados.</li>}
        </ul>
      </GdCard>
    </div>
  );
}
