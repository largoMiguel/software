import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { correspondenciaApi, type ActoAdministrativo } from "@/core/api/correspondencia";
import { formatApiError } from "@/core/api/errors";

const input = "w-full rounded-[0.3rem] border border-slate-300 px-3 py-2 text-sm";

/** Registro de actos administrativos (decretos, resoluciones): numeración anual propia. */
export default function CorrespondenciaActosPage() {
  const [items, setItems] = useState<ActoAdministrativo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ tipo: "resolucion", tipo_otro: "", descripcion: "", fecha: "" });
  const [doc, setDoc] = useState<File | null>(null);
  const [notif, setNotif] = useState<{ id: number; medio: string; destinatario: string; obs: string; file: File | null } | null>(null);

  async function load() {
    try {
      setItems((await correspondenciaApi.actos.list({ page_size: 100 })).results);
    } catch (err) {
      setError(formatApiError(err));
    }
  }
  useEffect(() => {
    void load();
  }, []);

  async function crear(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await correspondenciaApi.actos.create(form, doc ?? undefined);
      setShow(false);
      setForm({ tipo: "resolucion", tipo_otro: "", descripcion: "", fecha: "" });
      setDoc(null);
      await load();
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function notificar() {
    if (!notif) return;
    setBusy(true);
    try {
      await correspondenciaApi.actos.notificar(
        notif.id,
        { medio: notif.medio, destinatario: notif.destinatario, observaciones: notif.obs },
        notif.file ?? undefined,
      );
      setNotif(null);
      await load();
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-600">
          El número del acto (DEC/RES) es distinto del radicado de la comunicación que lo remite o notifica.
        </p>
        <button onClick={() => setShow(true)} className="inline-flex items-center gap-2 rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white">
          <Plus className="h-4 w-4" /> Registrar acto
        </button>
      </div>
      {error && <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Número</th>
              <th className="px-4 py-3">Fecha</th>
              <th className="px-4 py-3">Descripción</th>
              <th className="px-4 py-3">Notificaciones</th>
              <th className="px-4 py-3">Expediente</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">Sin actos registrados.</td>
              </tr>
            )}
            {items.map((a) => (
              <tr key={a.id}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-[#0e7490]">{a.numero}</td>
                <td className="whitespace-nowrap px-4 py-3">{a.fecha}</td>
                <td className="max-w-md px-4 py-3">{a.descripcion}</td>
                <td className="px-4 py-3">{a.notificaciones.length}</td>
                <td className="px-4 py-3">{a.expediente_codigo ?? "—"}</td>
                <td className="px-4 py-3">
                  <button className="text-xs font-medium text-[#0e7490]" onClick={() => setNotif({ id: a.id, medio: "", destinatario: "", obs: "", file: null })}>
                    Registrar notificación
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {show && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-16">
          <form onSubmit={crear} className="w-full max-w-lg space-y-3 rounded-xl bg-white p-5 shadow-xl">
            <h2 className="font-semibold">Registrar acto administrativo</h2>
            <select className={input} value={form.tipo} onChange={(e) => setForm({ ...form, tipo: e.target.value })}>
              <option value="decreto">Decreto</option>
              <option value="resolucion">Resolución</option>
              <option value="otro">Otro acto</option>
            </select>
            {form.tipo === "otro" && (
              <input className={input} required placeholder="Tipo de acto" value={form.tipo_otro} onChange={(e) => setForm({ ...form, tipo_otro: e.target.value })} />
            )}
            <input type="date" className={input} value={form.fecha} onChange={(e) => setForm({ ...form, fecha: e.target.value })} />
            <textarea rows={3} required className={input} placeholder="Descripción" value={form.descripcion} onChange={(e) => setForm({ ...form, descripcion: e.target.value })} />
            <input type="file" onChange={(e) => setDoc(e.target.files?.[0] ?? null)} />
            <div className="flex justify-end gap-2">
              <button type="button" className="rounded-[0.3rem] border border-slate-200 px-4 py-2 text-sm" onClick={() => setShow(false)}>Cancelar</button>
              <button disabled={busy} className="rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white disabled:opacity-60">Registrar</button>
            </div>
            <p className="text-xs text-slate-500">El número se asigna automáticamente y no se corrige ni se reutiliza.</p>
          </form>
        </div>
      )}

      {notif && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-16">
          <div className="w-full max-w-lg space-y-3 rounded-xl bg-white p-5 shadow-xl">
            <h2 className="font-semibold">Evidencia de notificación</h2>
            <input className={input} placeholder="Medio" value={notif.medio} onChange={(e) => setNotif({ ...notif, medio: e.target.value })} />
            <input className={input} placeholder="Destinatario" value={notif.destinatario} onChange={(e) => setNotif({ ...notif, destinatario: e.target.value })} />
            <textarea rows={2} className={input} placeholder="Observaciones" value={notif.obs} onChange={(e) => setNotif({ ...notif, obs: e.target.value })} />
            <input type="file" onChange={(e) => setNotif({ ...notif, file: e.target.files?.[0] ?? null })} />
            <div className="flex justify-end gap-2">
              <button className="rounded-[0.3rem] border border-slate-200 px-4 py-2 text-sm" onClick={() => setNotif(null)}>Cancelar</button>
              <button disabled={busy} onClick={notificar} className="rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white disabled:opacity-60">Registrar</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
