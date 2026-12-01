import { useEffect, useRef, useState } from "react";
import { CloudUpload, File as FileIcon, XCircle } from "lucide-react";
import {
  ACTUACION_OPTIONS,
  CANAL_OPTIONS,
  FORMA_DOCUMENTAL_OPTIONS,
  MAX_ARCHIVOS_CORRESPONDENCIA,
  MAX_FILE_SIZE_MB_CORR,
  NATURALEZA_OPTIONS,
  RESPUESTA_OPTIONS,
  TIPO_TERMINO_OPTIONS,
  correspondenciaApi,
  type CorrespondenciaWritePayload,
  type Sentido,
} from "@/core/api/correspondencia";
import { secretariasApi, type Secretaria } from "@/core/api/entities";
import { formatApiError } from "@/core/api/errors";
import { useAuthStore } from "@/core/auth/store";
import { gestionDocumentalApi, type UnidadAdministrativa } from "@/core/api/gestionDocumental";

const input = "w-full rounded-[0.3rem] border border-slate-300 px-3 py-2";

/** Radicación oficial (Ventanilla Única): entrada, salida o interna. */
export default function CorrespondenciaFormModal({
  defaultSentido,
  onClose,
  onCreated,
}: {
  defaultSentido: Sentido;
  onClose: () => void;
  onCreated?: (id: number) => void;
}) {
  const user = useAuthStore((s) => s.user);
  const [secretarias, setSecretarias] = useState<Secretaria[]>([]);
  const [unidades, setUnidades] = useState<UnidadAdministrativa[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [archivos, setArchivos] = useState<File[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const [form, setForm] = useState<CorrespondenciaWritePayload>({
    sentido: defaultSentido,
    canal: defaultSentido === "entrada" ? "presencial" : "correo",
    naturaleza: "",
    forma_documental: "oficio",
    actuaciones_requeridas: ["respuesta"],
    requiere_respuesta: "pendiente",
    tipo_termino: "legal",
    remitente_nombre: "",
    destinatario_nombre: "",
    asunto: "",
    descripcion: "",
    numero_folios: 1,
    secretaria_id: null,
    contacto_email: "",
    contacto_direccion: "",
    anonimo: false,
    firmado: false,
  });

  useEffect(() => {
    const entityId = user?.entity?.id;
    if (!entityId) return;
    secretariasApi.list(entityId).then((list) => setSecretarias(list.filter((s) => s.is_active !== false)));
    gestionDocumentalApi.unidades.list().then(setUnidades).catch(() => setUnidades([]));
  }, [user?.entity?.id]);

  function set<K extends keyof CorrespondenciaWritePayload>(key: K, value: CorrespondenciaWritePayload[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  const esEntrada = form.sentido === "entrada";
  const esSalida = form.sentido === "salida";
  const esInterna = form.sentido === "interna";

  function handleFiles(list: FileList | null) {
    if (!list?.length) return;
    const maxBytes = MAX_FILE_SIZE_MB_CORR * 1024 * 1024;
    const valid = Array.from(list).filter((f) => f.size <= maxBytes);
    if (valid.length < list.length) setError(`Algunos archivos superan ${MAX_FILE_SIZE_MB_CORR} MB y no se agregaron.`);
    setArchivos((prev) => [...prev, ...valid].slice(0, MAX_ARCHIVOS_CORRESPONDENCIA));
  }

  function formatSize(bytes: number) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function removeFile(index: number) {
    setArchivos((prev) => prev.filter((_, i) => i !== index));
  }

  function toggleActuacion(value: string) {
    const cur = form.actuaciones_requeridas ?? [];
    set("actuaciones_requeridas", cur.includes(value) ? cur.filter((v) => v !== value) : [...cur, value]);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload: CorrespondenciaWritePayload = { ...form };
      if (!payload.secretaria_id) delete payload.secretaria_id;
      if (!payload.naturaleza) delete payload.naturaleza;
      if (payload.tipo_termino !== "especial" && payload.tipo_termino !== "administrativo")
        delete payload.dias_habiles_respuesta;
      if (!esEntrada) {
        delete payload.tipo_termino;
        delete payload.naturaleza;
      }
      const created = archivos.length
        ? await correspondenciaApi.createWithFiles(payload, archivos)
        : await correspondenciaApi.create(payload);
      onCreated?.(created.id);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4 pt-10">
      <div className="w-full max-w-3xl rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-lg font-semibold text-[#111827]">Nueva radicación</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              El número se asigna automáticamente (consecutivo anual por entidad) y no puede modificarse.
            </p>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700">
            ✕
          </button>
        </div>
        <form onSubmit={submit} className="space-y-4 px-5 py-4">
          {error && (
            <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>
          )}

          <div className="grid gap-3 sm:grid-cols-3">
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Sentido</span>
              <select value={form.sentido} onChange={(e) => set("sentido", e.target.value as Sentido)} className={input}>
                <option value="entrada">Entrada (E-)</option>
                <option value="salida">Salida (S-)</option>
                <option value="interna">Interna (I-)</option>
              </select>
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Canal</span>
              <select value={form.canal} onChange={(e) => set("canal", e.target.value)} className={input}>
                {CANAL_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Forma documental</span>
              <select
                value={form.forma_documental || ""}
                onChange={(e) => set("forma_documental", e.target.value)}
                className={input}
              >
                {FORMA_DOCUMENTAL_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {esEntrada && (
            <fieldset className="space-y-3 rounded-lg border border-slate-200 p-3">
              <legend className="px-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Clasificación (puede completarse después)
              </legend>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="text-sm">
                  <span className="mb-1 block text-slate-600">Naturaleza</span>
                  <select value={form.naturaleza || ""} onChange={(e) => set("naturaleza", e.target.value)} className={input}>
                    <option value="">Pendiente de clasificación</option>
                    {NATURALEZA_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm">
                  <span className="mb-1 block text-slate-600">¿Requiere respuesta?</span>
                  <select
                    value={form.requiere_respuesta}
                    onChange={(e) => set("requiere_respuesta", e.target.value as "si" | "no" | "pendiente")}
                    className={input}
                  >
                    {RESPUESTA_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {form.requiere_respuesta === "no" && (
                <label className="block text-sm">
                  <span className="mb-1 block text-slate-600">Justificación (no puede usarse para evadir obligaciones legales)</span>
                  <textarea
                    rows={2}
                    required
                    value={form.justificacion_sin_respuesta || ""}
                    onChange={(e) => set("justificacion_sin_respuesta", e.target.value)}
                    className={input}
                  />
                </label>
              )}
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
                {ACTUACION_OPTIONS.map((o) => (
                  <label key={o.value} className="inline-flex items-center gap-1.5 text-slate-700">
                    <input
                      type="checkbox"
                      checked={(form.actuaciones_requeridas ?? []).includes(o.value)}
                      onChange={() => toggleActuacion(o.value)}
                    />
                    {o.label}
                  </label>
                ))}
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="text-sm">
                  <span className="mb-1 block text-slate-600">Término de respuesta</span>
                  <select
                    value={form.tipo_termino}
                    onChange={(e) => set("tipo_termino", e.target.value)}
                    className={input}
                  >
                    {TIPO_TERMINO_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                  {form.tipo_termino === "legal" && (
                    <span className="mt-1 block text-xs text-slate-500">
                      Se calcula por naturaleza: 15 / 10 / 30 días hábiles (Ley 1755).
                    </span>
                  )}
                </label>
                {(form.tipo_termino === "especial" || form.tipo_termino === "administrativo") && (
                  <label className="text-sm">
                    <span className="mb-1 block text-slate-600">Días hábiles</span>
                    <input
                      type="number"
                      min={1}
                      required
                      value={form.dias_habiles_respuesta ?? ""}
                      onChange={(e) => set("dias_habiles_respuesta", e.target.value ? Number(e.target.value) : null)}
                      className={input}
                    />
                  </label>
                )}
              </div>
              <div className="flex flex-wrap gap-4 text-sm">
                <label className="inline-flex items-center gap-1.5">
                  <input type="checkbox" checked={!!form.anonimo} onChange={(e) => set("anonimo", e.target.checked)} />
                  Petición anónima o verbal
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={!!form.contingencia}
                    onChange={(e) => set("contingencia", e.target.checked)}
                  />
                  Registro por contingencia (fecha de recepción anterior)
                </label>
              </div>
              {form.contingencia && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="text-sm">
                    <span className="mb-1 block text-slate-600">Fecha y hora real de recepción</span>
                    <input
                      type="datetime-local"
                      required
                      onChange={(e) =>
                        set("fecha_recepcion", e.target.value ? new Date(e.target.value).toISOString() : undefined)
                      }
                      className={input}
                    />
                  </label>
                  <label className="text-sm">
                    <span className="mb-1 block text-slate-600">Contingencia y evidencias</span>
                    <input
                      required
                      value={form.contingencia_nota || ""}
                      onChange={(e) => set("contingencia_nota", e.target.value)}
                      className={input}
                    />
                  </label>
                </div>
              )}
            </fieldset>
          )}

          {esInterna ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-sm">
                <span className="mb-1 block text-slate-600">Dependencia emisora (código)</span>
                <select
                  required
                  value={form.unidad_emisora_id || ""}
                  onChange={(e) => set("unidad_emisora_id", Number(e.target.value) || null)}
                  className={input}
                >
                  <option value="">Seleccionar…</option>
                  {unidades.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.codigo} — {u.nombre}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-slate-600">Dependencia receptora</span>
                <select
                  required
                  value={form.unidad_receptora_id || ""}
                  onChange={(e) => set("unidad_receptora_id", Number(e.target.value) || null)}
                  className={input}
                >
                  <option value="">Seleccionar…</option>
                  {unidades.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.codigo} — {u.nombre}
                    </option>
                  ))}
                </select>
              </label>
              {unidades.length === 0 && (
                <p className="text-xs text-amber-700 sm:col-span-2">
                  No hay dependencias con código. Créelas en Gestión documental → Clasificación (oficinas productoras).
                </p>
              )}
            </div>
          ) : (
            <label className="block text-sm">
              <span className="mb-1 block text-slate-600">
                {esEntrada ? "Dependencia (opcional: puede distribuirse después)" : "Dependencia que responde"}
              </span>
              <select
                value={form.secretaria_id || ""}
                onChange={(e) => set("secretaria_id", Number(e.target.value) || null)}
                className={input}
              >
                <option value="">Sin dependencia asignada</option>
                {secretarias.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.nombre}
                  </option>
                ))}
              </select>
            </label>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Remitente</span>
              <input
                required={!form.anonimo && !esSalida}
                value={form.remitente_nombre || ""}
                onChange={(e) => set("remitente_nombre", e.target.value)}
                placeholder={form.anonimo ? "Anónimo" : ""}
                className={input}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Destinatario</span>
              <input
                required={!esEntrada}
                value={form.destinatario_nombre || ""}
                onChange={(e) => set("destinatario_nombre", e.target.value)}
                className={input}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Correo de contacto</span>
              <input
                type="email"
                required={form.canal === "correo"}
                value={form.contacto_email || ""}
                onChange={(e) => set("contacto_email", e.target.value)}
                className={input}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-slate-600">Dirección de contacto</span>
              <input
                value={form.contacto_direccion || ""}
                onChange={(e) => set("contacto_direccion", e.target.value)}
                className={input}
              />
            </label>
          </div>

          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">Asunto</span>
            <input required value={form.asunto} onChange={(e) => set("asunto", e.target.value)} className={input} />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">Descripción</span>
            <textarea rows={3} value={form.descripcion || ""} onChange={(e) => set("descripcion", e.target.value)} className={input} />
          </label>

          {esSalida && (
            <fieldset className="space-y-2 rounded-lg border border-amber-200 bg-amber-50/50 p-3 text-sm">
              <label className="inline-flex items-start gap-2 text-slate-800">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={!!form.firmado}
                  onChange={(e) => set("firmado", e.target.checked)}
                />
                <span>
                  Confirmo que el documento está <strong>firmado</strong> mediante un mecanismo válido de la entidad.
                  Un documento pendiente de firma no puede radicarse como salida.
                </span>
              </label>
              <input
                value={form.firma_referencia || ""}
                onChange={(e) => set("firma_referencia", e.target.value)}
                placeholder="Mecanismo de firma (p. ej. firma manuscrita escaneada, firma electrónica institucional)"
                className={input}
              />
            </fieldset>
          )}

          <div className="text-sm">
            <span className="mb-2 block text-slate-600">
              Documentos adjuntos{" "}
              <span className="font-normal text-slate-400">
                (máx {MAX_ARCHIVOS_CORRESPONDENCIA} archivos · {MAX_FILE_SIZE_MB_CORR} MB c/u · PDF, imágenes,
                Office
)
              </span>
            </span>
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                handleFiles(e.dataTransfer.files);
              }}
              onClick={() => fileRef.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed px-4 py-5 text-center transition-all ${
                dragOver ? "border-[#3eafd4]/60 bg-[#3eafd4]/5" : "border-slate-200 bg-slate-50 hover:border-slate-300"
              }`}
            >
              <CloudUpload className="mx-auto mb-1 h-7 w-7 text-slate-300" />
              <div className="text-slate-500">Arrastra y suelta tus archivos aquí</div>
              <div className="text-xs text-slate-400">o</div>
              <span className="mt-1 inline-block text-sm font-medium text-[#0e7490]">Seleccionar archivos</span>
              <input
                ref={fileRef}
                type="file"
                multiple
                className="hidden"
                onChange={(e) => handleFiles(e.target.files)}
              />
            </div>
            {archivos.length > 0 && (
              <ul className="mt-3 flex flex-col gap-1.5">
                {archivos.map((f, i) => (
                  <li
                    key={`${f.name}-${i}`}
                    className="flex items-center gap-2 rounded-lg border border-slate-100 bg-white px-3 py-2"
                  >
                    <FileIcon className="h-4 w-4 flex-shrink-0 text-slate-400" />
                    <span className="flex-1 truncate text-slate-700">{f.name}</span>
                    <span className="text-xs text-slate-400">{formatSize(f.size)}</span>
                    <button
                      type="button"
                      onClick={(ev) => {
                        ev.stopPropagation();
                        removeFile(i);
                      }}
                      className="text-slate-400 hover:text-red-500"
                    >
                      <XCircle className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-[0.3rem] border border-slate-200 px-4 py-2 text-sm text-slate-600"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving || (esSalida && !form.firmado)}
              className="rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
            >
              {saving ? "Radicando…" : "Radicar"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
