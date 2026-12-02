import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Ban, FolderOpen, Paperclip, Pencil, Trash2 } from "lucide-react";
import {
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
import PQRSAssignmentPanel from "@/features/pqrs/PQRSAssignmentPanel";
import PQRSUserAssignmentPanel from "@/features/pqrs/PQRSUserAssignmentPanel";
import { EstadoBadge, slaBadge } from "./CorrespondenciaListPage";
import { Card, Field, Modal, btn, btnGhost, fmt, input } from "./ui";

type Tab = "detalle" | "gestion" | "correos" | "firma" | "historial";
type ModalKey = null | "rectificar" | "anular" | "termino" | "salida" | "expediente" | "envio" | "clasificar";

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
  const [tab, setTab] = useState<Tab>("detalle");
  const [modal, setModal] = useState<ModalKey>(null);
  const [secretarias, setSecretarias] = useState<Secretaria[]>([]);
  const [usuarios, setUsuarios] = useState<AppUser[]>([]);
  const [envioSel, setEnvioSel] = useState<Envio | null>(null);

  const [nuevoEstado, setNuevoEstado] = useState("");
  const [just, setJust] = useState("");
  const [rect, setRect] = useState<Record<string, string>>({});
  const [anul, setAnul] = useState<{ motivo: string; justificacion: string; acta: File | null }>({
    motivo: "",
    justificacion: "",
    acta: null,
  });
  const [term, setTerm] = useState({ tipo: "especial", dias: "", justificacion: "" });
  const [clas, setClas] = useState({ naturaleza: "", forma: "", requiere: "pendiente", justificacion: "" });
  const [salida, setSalida] = useState({ tipo: "respuesta_definitiva", firma: "", asunto: "", files: [] as File[] });
  const [envio, setEnvio] = useState({ medio: "correo_electronico", obs: "", evidencia: null as File | null });
  const [expedientes, setExpedientes] = useState<ExpedienteListItem[]>([]);
  const [series, setSeries] = useState<SerieDocumental[]>([]);
  const [exp, setExp] = useState({ existente: "", serie: "", titulo: "" });

  async function load() {
    if (!id) return;
    try {
      const data = await correspondenciaApi.get(Number(id));
      setItem(data);
      setNuevoEstado(data.estado);
      setError(null);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setLoading(true);
    setTab("detalle");
    void load();
  }, [id]);

  useEffect(() => {
    const entityId = user?.entity?.id;
    if (!entityId || !canOperate) return;
    secretariasApi.list(entityId).then((l) => setSecretarias(l.filter((s) => s.is_active !== false)));
    usersApi.list({ role: "contratista", page_size: 200 }).then(setUsuarios).catch(() => setUsuarios([]));
  }, [user?.entity?.id, canOperate]);

  async function run(fn: () => Promise<unknown>, closeModal = true) {
    setBusy(true);
    setError(null);
    try {
      const res = await fn();
      if (res && typeof res === "object" && "numero_radicado" in res) setItem(res as CorrespondenciaDetail);
      else await load();
      if (closeModal) setModal(null);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function abrirExpediente() {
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
    return <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>;
  if (!item) return null;

  const anulada = item.estado === "anulada";
  const esPqrs = item.pqrs_id != null;
  const esCiudadano = role === "ciudadano";
  const operable = canOperate && !anulada;
  const pqrsId = item.pqrs_id;

  const tabs: { key: Tab; label: string; visible: boolean }[] = [
    { key: "detalle", label: "Detalle", visible: true },
    { key: "gestion", label: "Gestión", visible: !esCiudadano },
    { key: "correos", label: "Correos", visible: esPqrs && !esCiudadano },
    { key: "firma", label: "Firma", visible: esPqrs && operable },
    { key: "historial", label: "Historial", visible: true },
  ];

  const volver = `/ventanilla${item.sentido === "salida" ? "?sentido=salida" : item.sentido === "interna" ? "?sentido=interna" : esPqrs ? "?origen=pqrs" : ""}`;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to={volver} className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#0e7490]">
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

      {error && <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      {anulada && item.anulacion && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <strong>Radicado anulado</strong> el {fmt(item.anulacion.fecha)} — {item.anulacion.motivo}.{" "}
          {item.anulacion.justificacion} · Acta: {item.anulacion.acta_nombre}. El número se conserva y no se reutiliza.
        </div>
      )}
      {!item.clasificacion_validada && canOperate && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          La clasificación fue sugerida por IA y debe ser validada por el responsable.
          <button className={btn} disabled={busy || !item.naturaleza} onClick={() => run(() => correspondenciaApi.validarClasificacion(item.id), false)}>
            Validar clasificación
          </button>
        </div>
      )}
      {!item.naturaleza && !esPqrs && operable && item.sentido === "entrada" && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          Pendiente de clasificación.
          <button className={btn} onClick={() => setModal("clasificar")}>Clasificar</button>
        </div>
      )}

      <div className="rounded-xl border-l-4 border-l-[#3eafd4] bg-white p-5 shadow-sm">
        <div className="font-mono text-sm text-[#0e7490]">{item.numero_radicado}</div>
        <h2 className="mt-1 text-xl font-bold text-[#111827]">{item.asunto}</h2>
        <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600">{item.descripcion || "Sin descripción."}</p>
      </div>

      <nav className="flex flex-wrap gap-1 border-b border-slate-200">
        {tabs
          .filter((t) => t.visible)
          .map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => setTab(t.key)}
              className={`border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${
                tab === t.key
                  ? "border-[#3eafd4] text-[#0e7490]"
                  : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-800"
              }`}
            >
              {t.label}
            </button>
          ))}
      </nav>

      {/* ───────────── DETALLE ───────────── */}
      {tab === "detalle" && (
        <div className="space-y-6">
          <Card title="Datos del radicado">
            <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
              <Field label="Sentido">{item.sentido_label}</Field>
              <Field label="Naturaleza">{item.naturaleza_label || "Pendiente de clasificación"}</Field>
              <Field label="Forma documental">{item.forma_documental_label}</Field>
              <Field label="Canal">{item.canal_label}</Field>
              <Field label="Remitente">{item.remitente_nombre}</Field>
              <Field label="Documento">{item.remitente_documento}</Field>
              <Field label="Correo">{item.contacto_email}</Field>
              <Field label="Dirección">{item.contacto_direccion}</Field>
              <Field label="Destinatario">{item.destinatario_nombre}</Field>
              <Field label="Dependencia principal">{item.secretaria_nombre ?? "Sin distribuir"}</Field>
              <Field label="Apoyo">{item.dependencias_apoyo.map((d) => d.nombre).join(", ")}</Field>
              <Field label="Funcionario">{item.assigned_to_nombre}</Field>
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
                  <button type="button" onClick={abrirExpediente} className="text-[#0e7490] hover:underline">
                    Vincular a expediente…
                  </button>
                ) : null}
              </Field>
            </div>
          </Card>

          {pqrsId && <PqrsGestionPanel pqrsId={pqrsId} seccion="detalle" onChanged={() => void load()} />}

          <Card title="Documentos">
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
                <li className="py-3 text-slate-400">Sin anexos del radicado.</li>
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
                        <button title="Solo los borradores pueden eliminarse" onClick={() => run(() => correspondenciaApi.deleteAnexo(item.id, a.id), false)} disabled={busy} className="text-slate-400 hover:text-red-500">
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

          {item.envios.length > 0 && (
            <Card title="Envío y entrega">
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
                    {operable && (
                      <div className="mt-2 flex flex-wrap gap-2">
                        {e.estado === "pendiente" && (
                          <button className={btn} onClick={() => { setEnvioSel(e); setEnvio({ medio: "correo_electronico", obs: "", evidencia: null }); setModal("envio"); }}>
                            Registrar envío
                          </button>
                        )}
                        {e.estado === "enviado" && (
                          <>
                            <button className={btnGhost} onClick={() => run(() => correspondenciaApi.registrarEntrega(item.id, e.id, true), false)}>Marcar entregado</button>
                            <button className={btnGhost} onClick={() => run(() => correspondenciaApi.registrarEntrega(item.id, e.id, false, "No entregado"), false)}>No entregado</button>
                          </>
                        )}
                        {e.estado === "no_entregado" && (
                          <button className={btn} onClick={() => run(() => correspondenciaApi.reenviar(item.id, e.id), false)}>Reenviar (mismo radicado)</button>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {/* ───────────── GESTIÓN ───────────── */}
      {tab === "gestion" && !esCiudadano && (
        <div className="space-y-6">
          {pqrsId ? (
            <PqrsGestionPanel pqrsId={pqrsId} seccion="gestion" onChanged={() => void load()} />
          ) : (
            operable && (
              <>
                <Card title="Asignación">
                  <div className="space-y-4">
                    <PQRSAssignmentPanel
                      assignedIds={item.secretaria ? [item.secretaria, ...item.dependencias_apoyo.map((d) => d.id)] : []}
                      assignedNames={[item.secretaria_nombre, ...item.dependencias_apoyo.map((d) => d.nombre)].filter(Boolean) as string[]}
                      secretarias={secretarias}
                      busy={busy}
                      onSave={(ids, justificacion) =>
                        ids.length &&
                        void run(() =>
                          correspondenciaApi.distribuir(item.id, {
                            secretaria_id: ids[0],
                            apoyo_ids: ids.slice(1),
                            assigned_to_id: item.assigned_to,
                            justificacion,
                          }),
                          false,
                        )
                      }
                    />
                    <PQRSUserAssignmentPanel
                      assignedIds={item.assigned_to ? [item.assigned_to] : []}
                      assignedNames={item.assigned_to_nombre ? [item.assigned_to_nombre] : []}
                      contratistas={usuarios}
                      busy={busy}
                      onSave={(ids, justificacion) =>
                        ids.length &&
                        void run(
                          () => correspondenciaApi.delegar(item.id, { assigned_to_id: ids[0], justificacion: justificacion || "Delegación" }),
                          false,
                        )
                      }
                    />
                    <button className={btnGhost} disabled={busy} onClick={() => run(() => correspondenciaApi.recibir(item.id), false)}>
                      Constatar recepción
                    </button>
                  </div>
                </Card>

                <Card title="Trámite y respuesta">
                  <div className="space-y-3 text-sm">
                    <div className="flex flex-wrap items-end gap-2">
                      <select className={`${input} max-w-xs`} value={nuevoEstado} onChange={(e) => setNuevoEstado(e.target.value)}>
                        {ESTADOS_MANUALES.map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                        {!ESTADOS_MANUALES.some((o) => o.value === item.estado) && <option value={item.estado}>{item.estado_label}</option>}
                      </select>
                      <input className={`${input} max-w-xs`} placeholder="Justificación (opcional)" value={just} onChange={(e) => setJust(e.target.value)} />
                      <button className={btnGhost} disabled={busy || nuevoEstado === item.estado} onClick={() => run(() => correspondenciaApi.cambiarEstado(item.id, nuevoEstado, just), false)}>
                        Actualizar estado
                      </button>
                      <button className={btnGhost} onClick={() => setModal("termino")}>Modificar término</button>
                    </div>
                    {item.sentido !== "salida" && (
                      <button className={btn} onClick={() => setModal("salida")}>Radicar respuesta (salida)</button>
                    )}
                    {["respondida", "gestionada_sin_respuesta"].includes(item.estado) && (
                      <button className={btn} disabled={busy} onClick={() => run(() => correspondenciaApi.cerrar(item.id), false)}>Finalizar</button>
                    )}
                  </div>
                </Card>
              </>
            )
          )}
        </div>
      )}

      {tab === "correos" && pqrsId && <PqrsGestionPanel pqrsId={pqrsId} seccion="correos" onChanged={() => void load()} />}
      {tab === "firma" && pqrsId && <PqrsGestionPanel pqrsId={pqrsId} seccion="firma" />}

      {/* ───────────── HISTORIAL (único) ───────────── */}
      {tab === "historial" && (
        <Card title="Historial de actuaciones">
          {item.historial.length === 0 ? (
            <p className="text-sm text-slate-400">Sin actuaciones.</p>
          ) : (
            <ol className="space-y-3">
              {item.historial.map((h, i) => (
                <li key={i} className="border-l-2 border-[#3eafd4]/40 pl-3 text-sm">
                  <div className="font-medium capitalize text-slate-800">
                    {(h.accion || h.tipo).replace(/_/g, " ")}
                  </div>
                  <div className="text-xs text-slate-500">
                    {fmt(h.fecha)}
                    {h.actor ? ` · ${h.actor}` : ""}
                  </div>
                  {h.texto && <div className="mt-0.5 whitespace-pre-wrap text-xs text-slate-600">{h.texto}</div>}
                </li>
              ))}
            </ol>
          )}
        </Card>
      )}

      {/* ───────────── MODALES ───────────── */}
      {modal === "rectificar" && (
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
          <button className={btn} disabled={busy || !(rect.justificacion ?? "").trim()} onClick={() => run(() => correspondenciaApi.rectificar(item.id, rect as { justificacion: string }))}>
            Guardar rectificación
          </button>
        </Modal>
      )}

      {modal === "anular" && (
        <Modal title={`Anular ${item.numero_radicado}`} onClose={() => setModal(null)}>
          <p className="text-xs text-slate-500">El radicado no se elimina: conserva su número e historial y el número no se reutiliza.</p>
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

      {modal === "termino" && (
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
          <button className={btn} disabled={busy || !term.justificacion.trim()} onClick={() => run(() => correspondenciaApi.termino(item.id, { tipo_termino: term.tipo, dias_habiles_respuesta: term.dias ? Number(term.dias) : null, justificacion: term.justificacion }))}>
            Guardar
          </button>
        </Modal>
      )}

      {modal === "clasificar" && (
        <Modal title="Clasificar comunicación" onClose={() => setModal(null)}>
          <select className={input} value={clas.naturaleza} onChange={(e) => setClas({ ...clas, naturaleza: e.target.value })}>
            <option value="">Naturaleza…</option>
            {NATURALEZA_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <select className={input} value={clas.forma} onChange={(e) => setClas({ ...clas, forma: e.target.value })}>
            <option value="">Forma documental…</option>
            {FORMA_DOCUMENTAL_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <select className={input} value={clas.requiere} onChange={(e) => setClas({ ...clas, requiere: e.target.value })}>
            {RESPUESTA_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{`¿Requiere respuesta? ${o.label}`}</option>
            ))}
          </select>
          {clas.requiere === "no" && (
            <textarea rows={2} className={input} placeholder="Justificación (obligatoria)" value={clas.justificacion} onChange={(e) => setClas({ ...clas, justificacion: e.target.value })} />
          )}
          <button className={btn} disabled={busy || !clas.naturaleza} onClick={() => run(() => correspondenciaApi.clasificar(item.id, { naturaleza: clas.naturaleza, forma_documental: clas.forma || undefined, requiere_respuesta: clas.requiere, justificacion_sin_respuesta: clas.justificacion }))}>
            Guardar clasificación
          </button>
        </Modal>
      )}

      {modal === "salida" && (
        <Modal title="Radicar respuesta (salida)" onClose={() => setModal(null)}>
          <select className={input} value={salida.tipo} onChange={(e) => setSalida({ ...salida, tipo: e.target.value })}>
            {TIPO_RELACION_OPTIONS.filter((o) => o.value !== "relacionada").map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <input className={input} placeholder="Asunto (opcional)" value={salida.asunto} onChange={(e) => setSalida({ ...salida, asunto: e.target.value })} />
          <input className={input} placeholder="Mecanismo de firma del documento (obligatorio: el documento debe estar firmado)" value={salida.firma} onChange={(e) => setSalida({ ...salida, firma: e.target.value })} />
          <input type="file" multiple onChange={(e) => setSalida({ ...salida, files: Array.from(e.target.files ?? []) })} />
          <button
            className={btn}
            disabled={busy || !salida.firma.trim()}
            onClick={() => run(() => correspondenciaApi.radicarSalida(item.id, { tipo_relacion: salida.tipo, firmado: true, firma_referencia: salida.firma, asunto: salida.asunto || undefined }, salida.files))}
          >
            Radicar salida
          </button>
        </Modal>
      )}

      {modal === "envio" && envioSel && (
        <Modal title="Registrar envío" onClose={() => setModal(null)}>
          <select className={input} value={envio.medio} onChange={(e) => setEnvio({ ...envio, medio: e.target.value })}>
            {MEDIO_ENVIO_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <input className={input} placeholder="Observaciones" value={envio.obs} onChange={(e) => setEnvio({ ...envio, obs: e.target.value })} />
          <input type="file" onChange={(e) => setEnvio({ ...envio, evidencia: e.target.files?.[0] ?? null })} />
          <button className={btn} disabled={busy} onClick={() => run(() => correspondenciaApi.registrarEnvio(item.id, envioSel.id, envio.medio, envio.obs, envio.evidencia ?? undefined))}>
            Registrar con fecha y hora actuales
          </button>
        </Modal>
      )}

      {modal === "expediente" && (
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
          <button className={btn} disabled={busy || (!exp.existente && !(exp.serie && exp.titulo))} onClick={() => run(() => correspondenciaApi.vincularExpediente(item.id, exp.existente ? { expediente_id: Number(exp.existente) } : { crear_serie_id: Number(exp.serie), crear_titulo: exp.titulo }))}>
            Vincular
          </button>
        </Modal>
      )}
    </div>
  );
}
