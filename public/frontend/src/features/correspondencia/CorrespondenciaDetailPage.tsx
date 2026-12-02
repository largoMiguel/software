import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Ban, FolderOpen, Paperclip, Pencil, Trash2 } from "lucide-react";
import {
  ACTUACION_OPTIONS,
  ESTADOS_MANUALES,
  FORMA_DOCUMENTAL_OPTIONS,
  MEDIO_ENVIO_OPTIONS,
  NATURALEZA_OPTIONS,
  RESPUESTA_OPTIONS,
  TIPO_RELACION_OPTIONS,
  TIPO_TERMINO_OPTIONS,
  correspondenciaApi,
  type CorrespondenciaDetail,
  type Envio,
} from "@/core/api/correspondencia";
import { secretariasApi, type Secretaria } from "@/core/api/entities";
import { formatApiError } from "@/core/api/errors";
import { gestionDocumentalApi, type ExpedienteListItem, type SerieDocumental } from "@/core/api/gestionDocumental";
import { usersApi, type AppUser } from "@/core/api/users";
import { primaryRole, useAuthStore } from "@/core/auth/store";
import PqrsGestionPanel from "@/features/pqrs/PqrsGestionPanel";
import { EstadoBadge, slaBadge } from "./CorrespondenciaListPage";

const input = "w-full rounded-[0.3rem] border border-slate-300 px-3 py-2 text-sm";
const btn = "rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white disabled:opacity-60";
const btnGhost =
  "rounded-[0.3rem] border border-slate-200 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50";
const fmt = (d: string | null) => (d ? new Date(d).toLocaleString("es-CO") : "—");

function Card({ title, children, tone }: { title: string; children: React.ReactNode; tone?: string }) {
  return (
    <section className={`rounded-xl border bg-white p-5 shadow-sm ${tone ?? "border-slate-200"}`}>
      <h3 className="mb-3 font-semibold text-[#111827]">{title}</h3>
      {children}
    </section>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-xs uppercase text-slate-400">{label}</div>
      <div className="text-slate-800">{children || "—"}</div>
    </div>
  );
}

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4 pt-16">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h2 className="font-semibold text-[#111827]">{title}</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700">
            ✕
          </button>
        </div>
        <div className="space-y-3 p-5">{children}</div>
      </div>
    </div>
  );
}

export default function CorrespondenciaDetailPage() {
  const { id } = useParams();
  const user = useAuthStore((s) => s.user);
  const role = primaryRole(user);
  const isAdmin = role === "admin";
  const canOperate = role === "admin" || role === "secretario";
  const [item, setItem] = useState<CorrespondenciaDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [secretarias, setSecretarias] = useState<Secretaria[]>([]);
  const [usuarios, setUsuarios] = useState<AppUser[]>([]);
  const [modal, setModal] = useState<null | "rectificar" | "anular" | "termino" | "salida" | "expediente" | "entrega">(null);
  const [envioSel, setEnvioSel] = useState<Envio | null>(null);

  // formularios
  const [clas, setClas] = useState({
    naturaleza: "",
    forma_documental: "",
    actuaciones: [] as string[],
    requiere: "pendiente",
    justificacion: "",
  });
  const [dist, setDist] = useState({ secretaria: "", apoyo: [] as number[], funcionario: "", justificacion: "" });
  const [nuevoEstado, setNuevoEstado] = useState("");
  const [just, setJust] = useState("");
  const [rect, setRect] = useState<Record<string, string>>({});
  const [anul, setAnul] = useState<{ motivo: string; justificacion: string; acta: File | null }>({
    motivo: "",
    justificacion: "",
    acta: null,
  });
  const [term, setTerm] = useState({ tipo: "especial", dias: "", justificacion: "" });
  const [salida, setSalida] = useState({
    tipo: "respuesta_definitiva",
    firmado: false,
    firma: "",
    asunto: "",
    files: [] as File[],
  });
  const [envio, setEnvio] = useState({ medio: "correo_electronico", obs: "", evidencia: null as File | null });
  const [expedientes, setExpedientes] = useState<ExpedienteListItem[]>([]);
  const [series, setSeries] = useState<SerieDocumental[]>([]);
  const [exp, setExp] = useState({ existente: "", serie: "", titulo: "" });

  async function load() {
    if (!id) return;
    try {
      const data = await correspondenciaApi.get(Number(id));
      apply(data);
      setError(null);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  }

  function apply(data: CorrespondenciaDetail) {
    setItem(data);
    setNuevoEstado(data.estado);
    setClas({
      naturaleza: data.naturaleza,
      forma_documental: data.forma_documental,
      actuaciones: data.actuaciones_requeridas ?? [],
      requiere: data.requiere_respuesta,
      justificacion: data.justificacion_sin_respuesta ?? "",
    });
  }

  useEffect(() => {
    setLoading(true);
    void load();
  }, [id]);

  useEffect(() => {
    const entityId = user?.entity?.id;
    if (!entityId || !canOperate) return;
    secretariasApi.list(entityId).then((l) => setSecretarias(l.filter((s) => s.is_active !== false)));
    usersApi.list({ page_size: 200 }).then(setUsuarios).catch(() => setUsuarios([]));
  }, [user?.entity?.id, canOperate]);

  async function run(fn: () => Promise<CorrespondenciaDetail | unknown>, closeModal = true) {
    setBusy(true);
    setError(null);
    try {
      const res = await fn();
      if (res && typeof res === "object" && "numero_radicado" in res) apply(res as CorrespondenciaDetail);
      else await load();
      if (closeModal) setModal(null);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function openExpediente() {
    setModal("expediente");
    try {
      const [e, s] = await Promise.all([
        gestionDocumentalApi.expedientes.list({ estado: "abierto", page_size: 100 }),
        gestionDocumentalApi.series.list({ page_size: 200 }),
      ]);
      setExpedientes(e.results);
      setSeries(s.results);
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  if (loading) return <div className="py-12 text-center text-slate-500">Cargando…</div>;
  if (error && !item)
    return (
      <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
    );
  if (!item) return null;

  const anulada = item.estado === "anulada";
  const esPqrs = item.pqrs_id != null;
  const esCiudadano = role === "ciudadano";
  const esEntrada = item.sentido === "entrada";
  const operable = canOperate && !anulada;
  const mod = (k: typeof modal) => modal === k;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to={`/ventanilla${item.sentido === "salida" ? "?sentido=salida" : item.sentido === "interna" ? "?sentido=interna" : item.pqrs_id ? "?origen=pqrs" : "?sentido=entrada"}`}
          className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#0e7490]"
        >
          <ArrowLeft className="h-4 w-4" /> Volver
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          {slaBadge(item.sla_status)}
          <EstadoBadge estado={item.estado} label={item.estado_label} />
          {operable && (
            <button
              type="button"
              onClick={() => {
                setRect({});
                setModal("rectificar");
              }}
              className="inline-flex items-center gap-1 rounded-[0.3rem] border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Pencil className="h-3.5 w-3.5" /> Rectificar datos
            </button>
          )}
          {isAdmin && !anulada && (
            <button
              type="button"
              onClick={() => setModal("anular")}
              className="inline-flex items-center gap-1 rounded-[0.3rem] border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
            >
              <Ban className="h-3.5 w-3.5" /> Anular radicado
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      {anulada && item.anulacion && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <strong>Radicado anulado</strong> el {fmt(item.anulacion.fecha)} — {item.anulacion.motivo}.{" "}
          {item.anulacion.justificacion} · Acta: {item.anulacion.acta_nombre} · Solicitó: {item.anulacion.solicitante_nombre}
          . El número se conserva y no se reutiliza.
        </div>
      )}
      {!item.clasificacion_validada && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          La clasificación fue sugerida por IA y debe ser validada por el responsable.
          {canOperate && (
            <button className={btn} disabled={busy || !item.naturaleza} onClick={() => run(() => correspondenciaApi.validarClasificacion(item.id), false)}>
              Validar clasificación
            </button>
          )}
        </div>
      )}

      <div className="rounded-xl border-l-4 border-l-[#3eafd4] bg-white p-5 shadow-sm">
        <div className="font-mono text-sm text-[#0e7490]">{item.numero_radicado}</div>
        <h2 className="mt-1 text-xl font-bold text-[#111827]">{item.asunto}</h2>
        <p className="mt-2 text-sm text-slate-600">{item.descripcion || "Sin descripción."}</p>
        <div className="mt-4 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Sentido">{item.sentido_label}</Field>
          <Field label="Forma documental">{item.forma_documental_label}</Field>
          <Field label="Naturaleza">{item.naturaleza_label || "Pendiente de clasificación"}</Field>
          <Field label="Canal">{item.canal_label}</Field>
          <Field label="Remitente">{item.remitente_nombre}</Field>
          <Field label="Destinatario">{item.destinatario_nombre}</Field>
          <Field label="Dependencia principal">{item.secretaria_nombre ?? "Sin distribuir"}</Field>
          <Field label="Funcionario">{item.assigned_to_nombre}</Field>
          <Field label="Apoyo">{item.dependencias_apoyo.map((d) => d.nombre).join(", ")}</Field>
          <Field label="Recepción real">{fmt(item.fecha_recepcion)}</Field>
          <Field label="Radicación">{fmt(item.fecha_radicacion)}</Field>
          <Field label="Término">
            {item.fecha_vencimiento
              ? `${new Date(item.fecha_vencimiento).toLocaleDateString("es-CO")} (${item.dias_habiles_respuesta} hábiles · ${item.tipo_termino})`
              : "Sin término"}
          </Field>
          <Field label="¿Requiere respuesta?">
            {RESPUESTA_OPTIONS.find((o) => o.value === item.requiere_respuesta)?.label}
            {item.justificacion_sin_respuesta ? ` — ${item.justificacion_sin_respuesta}` : ""}
          </Field>
          {item.contingencia && <Field label="Contingencia">{item.contingencia_nota}</Field>}
          {item.unidad_emisora_nombre && <Field label="Dependencia emisora">{item.unidad_emisora_nombre}</Field>}
          {item.unidad_receptora_nombre && <Field label="Dependencia receptora">{item.unidad_receptora_nombre}</Field>}
          <Field label="Expediente">
            {item.expediente ? (
              <Link to={`/gestion-documental/expedientes/${item.expediente}`} className="inline-flex items-center gap-1 text-[#0e7490] hover:underline">
                <FolderOpen className="h-4 w-4" /> {item.expediente_codigo}
              </Link>
            ) : operable ? (
              <button type="button" onClick={openExpediente} className="text-[#0e7490] hover:underline">
                Vincular a expediente…
              </button>
            ) : null}
          </Field>
        </div>
      </div>

      {esPqrs && item.pqrs_id && (
        <PqrsGestionPanel pqrsId={item.pqrs_id} onChanged={() => void load()} />
      )}

      {operable && !esPqrs && (
        <div className="grid gap-6 lg:grid-cols-2">
          {esEntrada && (
            <Card title="Clasificación">
              <div className="space-y-3 text-sm">
                <select className={input} value={clas.naturaleza} onChange={(e) => setClas({ ...clas, naturaleza: e.target.value })}>
                  <option value="">Naturaleza…</option>
                  {NATURALEZA_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
                <select className={input} value={clas.forma_documental} onChange={(e) => setClas({ ...clas, forma_documental: e.target.value })}>
                  <option value="">Forma documental…</option>
                  {FORMA_DOCUMENTAL_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
                <div className="flex flex-wrap gap-x-3 gap-y-1">
                  {ACTUACION_OPTIONS.map((o) => (
                    <label key={o.value} className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={clas.actuaciones.includes(o.value)}
                        onChange={() =>
                          setClas({
                            ...clas,
                            actuaciones: clas.actuaciones.includes(o.value)
                              ? clas.actuaciones.filter((a) => a !== o.value)
                              : [...clas.actuaciones, o.value],
                          })
                        }
                      />
                      {o.label}
                    </label>
                  ))}
                </div>
                <select className={input} value={clas.requiere} onChange={(e) => setClas({ ...clas, requiere: e.target.value })}>
                  {RESPUESTA_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{`¿Requiere respuesta? ${o.label}`}</option>
                  ))}
                </select>
                {clas.requiere === "no" && (
                  <textarea rows={2} className={input} placeholder="Justificación (obligatoria)" value={clas.justificacion} onChange={(e) => setClas({ ...clas, justificacion: e.target.value })} />
                )}
                <button
                  className={btn}
                  disabled={busy || !clas.naturaleza}
                  onClick={() =>
                    run(() =>
                      correspondenciaApi.clasificar(item.id, {
                        naturaleza: clas.naturaleza,
                        forma_documental: clas.forma_documental || undefined,
                        actuaciones_requeridas: clas.actuaciones,
                        requiere_respuesta: clas.requiere,
                        justificacion_sin_respuesta: clas.justificacion,
                      }),
                      false,
                    )
                  }
                >
                  Guardar clasificación
                </button>
              </div>
            </Card>
          )}

          <Card title="Distribución y asignación">
            <div className="space-y-3 text-sm">
              <select className={input} value={dist.secretaria} onChange={(e) => setDist({ ...dist, secretaria: e.target.value })}>
                <option value="">Dependencia principal…</option>
                {secretarias.map((s) => (
                  <option key={s.id} value={s.id}>{s.nombre}</option>
                ))}
              </select>
              <select
                multiple
                className={`${input} h-20`}
                value={dist.apoyo.map(String)}
                onChange={(e) => setDist({ ...dist, apoyo: Array.from(e.target.selectedOptions).map((o) => Number(o.value)) })}
                title="Dependencias de apoyo"
              >
                {secretarias.map((s) => (
                  <option key={s.id} value={s.id}>{`Apoyo: ${s.nombre}`}</option>
                ))}
              </select>
              <select className={input} value={dist.funcionario} onChange={(e) => setDist({ ...dist, funcionario: e.target.value })}>
                <option value="">Funcionario responsable (opcional)…</option>
                {usuarios.map((u) => (
                  <option key={u.id} value={u.id}>{u.full_name || u.email}</option>
                ))}
              </select>
              <textarea
                rows={2}
                className={input}
                placeholder={item.secretaria ? "Justificación del traslado / reasignación (obligatoria)" : "Observaciones"}
                value={dist.justificacion}
                onChange={(e) => setDist({ ...dist, justificacion: e.target.value })}
              />
              <p className="text-xs text-slate-500">
                Los traslados no generan un nuevo radicado ni reinician el término de respuesta.
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  className={btn}
                  disabled={busy || !dist.secretaria}
                  onClick={() =>
                    run(
                      () =>
                        correspondenciaApi.distribuir(item.id, {
                          secretaria_id: Number(dist.secretaria),
                          apoyo_ids: dist.apoyo,
                          assigned_to_id: dist.funcionario ? Number(dist.funcionario) : null,
                          justificacion: dist.justificacion,
                        }),
                      false,
                    )
                  }
                >
                  {item.secretaria ? "Trasladar / reasignar" : "Distribuir"}
                </button>
                <button className={btnGhost} disabled={busy} onClick={() => run(() => correspondenciaApi.recibir(item.id), false)}>
                  Constatar recepción
                </button>
              </div>
            </div>
          </Card>
        </div>
      )}

      <Card title="Historial de distribución y recepción">
        {item.distribuciones.length === 0 ? (
          <p className="text-sm text-slate-400">Sin distribuciones registradas.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-1 pr-4">Tipo</th>
                  <th className="pr-4">Dependencia</th>
                  <th className="pr-4">Funcionario</th>
                  <th className="pr-4">Distribuyó</th>
                  <th className="pr-4">Recibió</th>
                  <th>Justificación</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {item.distribuciones.map((d) => (
                  <tr key={d.id} className={d.activa ? "" : "text-slate-400"}>
                    <td className="py-1.5 pr-4">{d.tipo_label}{d.es_principal ? " ★" : ""}</td>
                    <td className="pr-4">{d.secretaria_nombre ?? "—"}</td>
                    <td className="pr-4">{d.funcionario_nombre ?? "—"}</td>
                    <td className="pr-4">{d.distribuido_por_nombre ?? "—"}<div className="text-xs">{fmt(d.fecha_distribucion)}</div></td>
                    <td className="pr-4">{d.recibido_por_nombre ?? "Pendiente"}<div className="text-xs">{d.fecha_recepcion ? fmt(d.fecha_recepcion) : ""}</div></td>
                    <td>{d.justificacion}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {operable && !esPqrs && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Estado del trámite">
            <div className="space-y-3 text-sm">
              <select className={input} value={nuevoEstado} onChange={(e) => setNuevoEstado(e.target.value)}>
                {ESTADOS_MANUALES.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
                {!ESTADOS_MANUALES.some((o) => o.value === item.estado) && (
                  <option value={item.estado}>{item.estado_label}</option>
                )}
              </select>
              <input className={input} placeholder="Justificación (opcional)" value={just} onChange={(e) => setJust(e.target.value)} />
              <div className="flex flex-wrap gap-2">
                <button
                  className={btnGhost}
                  disabled={busy || nuevoEstado === item.estado}
                  onClick={() => run(() => correspondenciaApi.cambiarEstado(item.id, nuevoEstado, just), false)}
                >
                  Actualizar estado
                </button>
                <button className={btnGhost} onClick={() => setModal("termino")}>
                  Modificar término
                </button>
                {["respondida", "gestionada_sin_respuesta"].includes(item.estado) && (
                  <button className={btn} disabled={busy} onClick={() => run(() => correspondenciaApi.cerrar(item.id), false)}>
                    Finalizar
                  </button>
                )}
              </div>
              <p className="text-xs text-slate-500">
                El flujo de respuesta: elaboración → revisión → firma → radicación de salida → envío. Sin respuesta:
                constancia y justificación.
              </p>
            </div>
          </Card>

          {item.sentido !== "salida" && (
            <Card title="Respuesta (radicación de salida)">
              <p className="mb-3 text-sm text-slate-600">
                La respuesta se radica con un consecutivo de salida propio y queda relacionada con esta comunicación.
              </p>
              <button className={btn} onClick={() => setModal("salida")}>
                Radicar salida
              </button>
            </Card>
          )}
        </div>
      )}

      {(item.sentido === "salida" || item.envios.length > 0) && (
        <Card title="Envío y seguimiento de entrega">
          <div className="space-y-3 text-sm">
            {item.envios.map((e) => (
              <div key={e.id} className="rounded-lg border border-slate-100 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <strong>{e.destinatario_nombre}</strong> · {e.destinatario_contacto || "sin contacto"}
                    {e.reenvio_de && <span className="ml-2 text-xs text-slate-400">(reenvío)</span>}
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium">{e.estado_label}</span>
                </div>
                <div className="mt-1 text-xs text-slate-500">
                  {e.medio_label} · enviado {fmt(e.fecha_envio)} · entregado {fmt(e.fecha_entrega)}
                  {e.evidencia_nombre ? ` · evidencia: ${e.evidencia_nombre}` : ""}
                </div>
                {e.observaciones && <div className="mt-1 text-xs text-slate-600">{e.observaciones}</div>}
                {operable && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {e.estado === "pendiente" && (
                      <button className={btn} onClick={() => { setEnvioSel(e); setEnvio({ medio: "correo_electronico", obs: "", evidencia: null }); setModal("entrega"); }}>
                        Registrar envío
                      </button>
                    )}
                    {e.estado === "enviado" && (
                      <>
                        <button className={btnGhost} onClick={() => run(() => correspondenciaApi.registrarEntrega(item.id, e.id, true), false)}>
                          Marcar entregado
                        </button>
                        <button className={btnGhost} onClick={() => run(() => correspondenciaApi.registrarEntrega(item.id, e.id, false, "No entregado"), false)}>
                          No entregado
                        </button>
                      </>
                    )}
                    {e.estado === "no_entregado" && (
                      <button className={btn} onClick={() => run(() => correspondenciaApi.reenviar(item.id, e.id), false)}>
                        Reenviar (mismo radicado)
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
            {item.envios.length === 0 && <p className="text-slate-400">Sin envíos registrados.</p>}
          </div>
        </Card>
      )}

      {(item.relaciones.entrantes.length > 0 || item.relaciones.salientes.length > 0) && (
        <Card title="Comunicaciones relacionadas">
          <ul className="space-y-1 text-sm">
            {[...item.relaciones.salientes, ...item.relaciones.entrantes].map((r) => {
              const otro = r.origen === item.id ? { id: r.destino, rad: r.destino_radicado } : { id: r.origen, rad: r.origen_radicado };
              return (
                <li key={r.id}>
                  <span className="text-slate-500">{r.tipo_label}: </span>
                  <Link to={`/ventanilla/${otro.id}`} className="font-mono text-[#0e7490] hover:underline">
                    {otro.rad}
                  </Link>
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      <Card title="Anexos">
        <div className="mb-3 flex flex-wrap gap-2">
          {!anulada && !esCiudadano &&
            [
              ["solicitud", "Solicitud"],
              ["respuesta", "Respuesta"],
              ["borrador", "Borrador de respuesta"],
            ].map(([tipo, label]) => (
              <label key={tipo} className="cursor-pointer rounded-[0.3rem] border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50">
                <Paperclip className="mr-1 inline h-3.5 w-3.5" />
                {label}
                <input
                  type="file"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void run(() => correspondenciaApi.uploadAnexo(item.id, f, tipo), false);
                  }}
                />
              </label>
            ))}
        </div>
        <ul className="divide-y divide-slate-100 text-sm">
          {item.anexos.length === 0 ? (
            <li className="py-3 text-slate-400">Sin anexos.</li>
          ) : (
            item.anexos.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2 py-2">
                <div>
                  <div className="font-medium text-slate-800">{a.nombre}</div>
                  <div className="text-xs text-slate-400">{a.tipo}</div>
                </div>
                <div className="flex items-center gap-3">
                  {a.url && (
                    <a href={a.url} target="_blank" rel="noopener noreferrer" className="text-xs font-medium text-[#3eafd4] hover:underline">
                      Ver
                    </a>
                  )}
                  {a.tipo === "borrador" && !anulada && (
                    <button
                      title="Solo los borradores pueden eliminarse"
                      onClick={() => run(() => correspondenciaApi.deleteAnexo(item.id, a.id), false)}
                      disabled={busy}
                      className="text-slate-400 hover:text-red-500"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </li>
            ))
          )}
        </ul>
        <p className="mt-2 text-xs text-slate-400">Los anexos oficiales se conservan; solo los borradores pueden eliminarse.</p>
      </Card>

      <Card title="Historial de actuaciones">
        <ol className="space-y-3">
          {item.eventos.map((ev) => (
            <li key={ev.id} className="border-l-2 border-[#3eafd4]/40 pl-3 text-sm">
              <div className="font-medium text-slate-800">{ev.tipo.replace(/_/g, " ")}</div>
              <div className="text-xs text-slate-500">
                {fmt(ev.created_at)}
                {ev.actor_nombre ? ` · ${ev.actor_nombre}` : ""}
              </div>
              {typeof ev.detalle?.justificacion === "string" && (
                <div className="text-xs text-slate-600">{ev.detalle.justificacion}</div>
              )}
            </li>
          ))}
        </ol>
      </Card>

      {mod("rectificar") && (
        <Modal title="Rectificar datos (el número y el sentido no cambian)" onClose={() => setModal(null)}>
          {[
            ["asunto", "Asunto", item.asunto],
            ["remitente_nombre", "Remitente", item.remitente_nombre],
            ["destinatario_nombre", "Destinatario", item.destinatario_nombre],
            ["contacto_email", "Correo", item.contacto_email],
            ["contacto_direccion", "Dirección", item.contacto_direccion],
          ].map(([k, label, val]) => (
            <label key={k} className="block text-sm">
              <span className="mb-1 block text-slate-600">{label}</span>
              <input className={input} defaultValue={val} onChange={(e) => setRect({ ...rect, [k]: e.target.value })} />
            </label>
          ))}
          <textarea rows={2} className={input} placeholder="Justificación de la rectificación (obligatoria)" value={rect.justificacion ?? ""} onChange={(e) => setRect({ ...rect, justificacion: e.target.value })} />
          <button
            className={btn}
            disabled={busy || !(rect.justificacion ?? "").trim()}
            onClick={() => run(() => correspondenciaApi.rectificar(item.id, rect as { justificacion: string }))}
          >
            Guardar rectificación
          </button>
        </Modal>
      )}

      {mod("anular") && (
        <Modal title={`Anular ${item.numero_radicado}`} onClose={() => setModal(null)}>
          <p className="text-xs text-slate-500">
            El radicado no se elimina: conserva su número y su historial, y el número no se reutiliza.
          </p>
          <input className={input} placeholder="Motivo" value={anul.motivo} onChange={(e) => setAnul({ ...anul, motivo: e.target.value })} />
          <textarea rows={3} className={input} placeholder="Justificación (mín. 10 caracteres)" value={anul.justificacion} onChange={(e) => setAnul({ ...anul, justificacion: e.target.value })} />
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">Acta firmada por el jefe del área responsable</span>
            <input type="file" onChange={(e) => setAnul({ ...anul, acta: e.target.files?.[0] ?? null })} />
          </label>
          <button
            className="rounded-[0.3rem] bg-red-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
            disabled={busy || !anul.motivo || anul.justificacion.length < 10 || !anul.acta}
            onClick={() => run(() => correspondenciaApi.anular(item.id, { motivo: anul.motivo, justificacion: anul.justificacion, acta: anul.acta! }))}
          >
            Anular radicado
          </button>
        </Modal>
      )}

      {mod("termino") && (
        <Modal title="Modificar término de respuesta" onClose={() => setModal(null)}>
          <select className={input} value={term.tipo} onChange={(e) => setTerm({ ...term, tipo: e.target.value })}>
            {TIPO_TERMINO_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          {(term.tipo === "especial" || term.tipo === "administrativo") && (
            <input type="number" min={1} className={input} placeholder="Días hábiles" value={term.dias} onChange={(e) => setTerm({ ...term, dias: e.target.value })} />
          )}
          <textarea rows={2} className={input} placeholder="Justificación (obligatoria)" value={term.justificacion} onChange={(e) => setTerm({ ...term, justificacion: e.target.value })} />
          <button
            className={btn}
            disabled={busy || !term.justificacion.trim()}
            onClick={() =>
              run(() =>
                correspondenciaApi.termino(item.id, {
                  tipo_termino: term.tipo,
                  dias_habiles_respuesta: term.dias ? Number(term.dias) : null,
                  justificacion: term.justificacion,
                }),
              )
            }
          >
            Guardar
          </button>
        </Modal>
      )}

      {mod("salida") && (
        <Modal title="Radicar salida" onClose={() => setModal(null)}>
          <select className={input} value={salida.tipo} onChange={(e) => setSalida({ ...salida, tipo: e.target.value })}>
            {TIPO_RELACION_OPTIONS.filter((o) => o.value !== "relacionada").map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <input className={input} placeholder="Asunto (opcional)" value={salida.asunto} onChange={(e) => setSalida({ ...salida, asunto: e.target.value })} />
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={salida.firmado} onChange={(e) => setSalida({ ...salida, firmado: e.target.checked })} />
            El documento de respuesta está firmado con un mecanismo válido (no se simulan firmas).
          </label>
          <input className={input} placeholder="Mecanismo de firma" value={salida.firma} onChange={(e) => setSalida({ ...salida, firma: e.target.value })} />
          <input type="file" multiple onChange={(e) => setSalida({ ...salida, files: Array.from(e.target.files ?? []) })} />
          <button
            className={btn}
            disabled={busy || !salida.firmado}
            onClick={() =>
              run(
                () =>
                  correspondenciaApi.radicarSalida(
                    item.id,
                    {
                      tipo_relacion: salida.tipo,
                      firmado: salida.firmado,
                      firma_referencia: salida.firma,
                      asunto: salida.asunto || undefined,
                    },
                    salida.files,
                  ),
              ).then(() => load())
            }
          >
            Radicar salida
          </button>
        </Modal>
      )}

      {mod("entrega") && envioSel && (
        <Modal title="Registrar envío" onClose={() => setModal(null)}>
          <select className={input} value={envio.medio} onChange={(e) => setEnvio({ ...envio, medio: e.target.value })}>
            {MEDIO_ENVIO_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <input className={input} placeholder="Observaciones" value={envio.obs} onChange={(e) => setEnvio({ ...envio, obs: e.target.value })} />
          <input type="file" onChange={(e) => setEnvio({ ...envio, evidencia: e.target.files?.[0] ?? null })} />
          <button
            className={btn}
            disabled={busy}
            onClick={() => run(() => correspondenciaApi.registrarEnvio(item.id, envioSel.id, envio.medio, envio.obs, envio.evidencia ?? undefined))}
          >
            Registrar con fecha y hora actuales
          </button>
        </Modal>
      )}

      {mod("expediente") && (
        <Modal title="Vincular a expediente" onClose={() => setModal(null)}>
          <select className={input} value={exp.existente} onChange={(e) => setExp({ ...exp, existente: e.target.value })}>
            <option value="">Expediente existente…</option>
            {expedientes.map((x) => (
              <option key={x.id} value={x.id}>{`${x.codigo} — ${x.titulo}`}</option>
            ))}
          </select>
          <div className="text-center text-xs text-slate-400">o crear uno nuevo (solo si no pertenece a un trámite existente)</div>
          <select className={input} value={exp.serie} onChange={(e) => setExp({ ...exp, serie: e.target.value })}>
            <option value="">Serie / subserie…</option>
            {series.map((s) => (
              <option key={s.id} value={s.id}>{`${s.codigo} — ${s.nombre}`}</option>
            ))}
          </select>
          <input className={input} placeholder="Título del expediente" value={exp.titulo} onChange={(e) => setExp({ ...exp, titulo: e.target.value })} />
          <button
            className={btn}
            disabled={busy || (!exp.existente && !(exp.serie && exp.titulo))}
            onClick={() =>
              run(() =>
                correspondenciaApi.vincularExpediente(
                  item.id,
                  exp.existente
                    ? { expediente_id: Number(exp.existente) }
                    : { crear_serie_id: Number(exp.serie), crear_titulo: exp.titulo },
                ),
              )
            }
          >
            Vincular
          </button>
        </Modal>
      )}
    </div>
  );
}
