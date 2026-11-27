import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { CheckCircle2, ClipboardCheck, Loader2 } from "lucide-react";
import type { PdmActividad, PdmEvidenciaArchivo } from "@/core/api/pdm";
import { useAuthenticatedImage } from "@/features/pdm/useAuthenticatedImage";
import type { Secretaria } from "@/core/api/entities";
import type { AppUser } from "@/core/api/users";
import { PdmAlert, PdmCard, PdmModal } from "@/features/pdm/components/PdmUi";
import { pdmBtnPrimary, pdmBtnSecondary, pdmInput, pdmSelect } from "@/features/pdm/pdmStyles";
import {
  calcularMetaDisponible,
  formatearNumero,
  validarMetaActividad,
  type ResumenProducto,
} from "@/features/pdm/pdmUtils";

export interface ActividadFormValues {
  nombre: string;
  descripcion: string;
  responsable_secretaria_id: number | null;
  responsable_usuario_id: number | null;
  estado: PdmActividad["estado"];
  fecha_ejecucion: string;
  meta_ejecutar: number;
  evidencia_url: string;
  imagenes_nuevas: File[];
  archivos_eliminar: number[];
}

interface PdmActividadModalProps {
  open: boolean;
  anio: number;
  producto: ResumenProducto;
  secretarias: Secretaria[];
  contratistas?: AppUser[];
  canDelegate?: boolean;
  actividadEnEdicion: PdmActividad | null;
  secretariaUsuarioId?: number | null;
  esSecretario: boolean;
  saving: boolean;
  onClose: () => void;
  onSave: (values: ActividadFormValues) => Promise<void>;
}

const EMPTY_FORM: ActividadFormValues = {
  nombre: "",
  descripcion: "",
  responsable_secretaria_id: null,
  responsable_usuario_id: null,
  estado: "COMPLETADA",
  fecha_ejecucion: "",
  meta_ejecutar: 0,
  evidencia_url: "",
  imagenes_nuevas: [],
  archivos_eliminar: [],
};

const MAX_IMAGENES_EVIDENCIA = 4;
const ALLOWED_IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".gif", ".webp"];
const ALLOWED_IMAGE_MIMES = new Set(["image/png", "image/jpeg", "image/gif", "image/webp"]);

function validateEvidenciaImage(file: File): string | null {
  const ext = file.name.includes(".") ? file.name.slice(file.name.lastIndexOf(".")).toLowerCase() : "";
  if (ALLOWED_IMAGE_EXTENSIONS.includes(ext)) return null;
  if (ALLOWED_IMAGE_MIMES.has(file.type.toLowerCase())) return null;
  return `Tipo no permitido (${ext || file.type || "sin extensión"}). Use PNG, JPG, GIF o WEBP.`;
}

interface ImagenEvidenciaLocal {
  id: string;
  file: File;
  previewUrl: string;
}

function extensionImagen(file: File): string {
  const fromName = file.name.includes(".") ? file.name.slice(file.name.lastIndexOf(".") + 1).toLowerCase() : "";
  if (fromName) return fromName.replace("jpeg", "jpg");
  const fromType = file.type.split("/")[1]?.toLowerCase().replace("jpeg", "jpg");
  return fromType || "png";
}

function nombreArchivoUnico(file: File, index: number): File {
  const base = file.name?.replace(/\.[^.]+$/, "") || "evidencia";
  const ext = extensionImagen(file);
  return new File([file], `${base}-${Date.now()}-${index}.${ext}`, {
    type: file.type,
    lastModified: file.lastModified,
  });
}

function revocarPreviews(imagenes: ImagenEvidenciaLocal[]) {
  imagenes.forEach((img) => URL.revokeObjectURL(img.previewUrl));
}

function mimeImagenAExtension(mime: string): string {
  const n = mime.toLowerCase();
  if (n.includes("jpeg") || n.includes("jpg")) return "jpg";
  if (n.includes("gif")) return "gif";
  if (n.includes("webp")) return "webp";
  return "png";
}

function archivoDesdeDataUrl(src: string, index: number): File | null {
  const trimmed = src.trim();
  const match = trimmed.match(/^data:(image\/[\w.+-]+);base64,([\s\S]+)$/i);
  if (!match) return null;
  let mime = match[1].toLowerCase();
  if (mime === "image/jpg") mime = "image/jpeg";
  if (!ALLOWED_IMAGE_MIMES.has(mime)) return null;
  const b64 = match[2].replace(/\s/g, "");
  try {
    const binary = atob(b64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    const ext = mimeImagenAExtension(mime);
    return new File([bytes], `documento-${index}.${ext}`, { type: mime });
  } catch {
    return null;
  }
}

/** Excel/Word suelen exponer varias imágenes en HTML y un solo PNG compuesto. */
function archivosDesdeHtml(html: string): File[] {
  const vistas = new Set<string>();
  const out: File[] = [];

  const registrarDataUrl = (src: string) => {
    if (!src.startsWith("data:image/")) return;
    const huella = `${src.length}:${src.slice(0, 48)}`;
    if (vistas.has(huella)) return;
    vistas.add(huella);
    const file = archivoDesdeDataUrl(src, out.length);
    if (file) out.push(file);
  };

  const dataUrlEnHtml = html.match(/data:image\/(?:png|jpeg|jpg|gif|webp);base64,[A-Za-z0-9+/=\s]+/gi) || [];
  dataUrlEnHtml.forEach((src) => registrarDataUrl(src));

  if (!out.length) {
    const doc = new DOMParser().parseFromString(html, "text/html");
    doc.querySelectorAll("img[src]").forEach((img) => {
      registrarDataUrl(img.getAttribute("src") || "");
    });
  }

  return out;
}

function archivosBinariosDesdeTransfer(clipboardData: DataTransfer): File[] {
  const vistas = new Set<string>();
  const out: File[] = [];

  const registrar = (raw: File | null) => {
    if (!raw?.type.startsWith("image/")) return;
    const key = `${raw.size}:${raw.lastModified}:${raw.name}`;
    if (vistas.has(key)) return;
    vistas.add(key);
    out.push(raw);
  };

  Array.from(clipboardData.files).forEach((f) => registrar(f));
  if (!out.length) {
    for (const item of clipboardData.items) {
      if (item.kind !== "file") continue;
      registrar(item.getAsFile());
    }
  }
  return out;
}

function combinarImagenesPortapapeles(htmlImages: File[], binarios: File[]): File[] {
  const htmlOk = htmlImages.filter((f) => !validateEvidenciaImage(f));
  const binOk = binarios.filter((f) => !validateEvidenciaImage(f));
  let elegidos: File[];
  if (htmlOk.length >= 2) elegidos = htmlOk;
  else if (htmlOk.length > binOk.length) elegidos = htmlOk;
  else if (binOk.length) elegidos = binOk;
  else elegidos = htmlOk;
  return elegidos.map((f, index) => nombreArchivoUnico(f, index));
}

function archivosDesdePortapapeles(clipboardData: DataTransfer | null): File[] {
  if (!clipboardData) return [];
  const html = clipboardData.getData("text/html");
  const htmlImages = html ? archivosDesdeHtml(html) : [];
  const binarios = archivosBinariosDesdeTransfer(clipboardData);
  return combinarImagenesPortapapeles(htmlImages, binarios);
}

async function archivosDesdeClipboardApi(): Promise<File[]> {
  if (!navigator.clipboard?.read) return [];
  const items = await navigator.clipboard.read();
  let html = "";
  const binarios: File[] = [];

  for (const item of items) {
    const htmlType = item.types.find((t) => t === "text/html" || t.startsWith("text/html;"));
    if (htmlType) {
      try {
        html += await (await item.getType(htmlType)).text();
      } catch {
        /* tipo no legible en este navegador */
      }
    }
    for (const type of item.types) {
      if (!type.startsWith("image/")) continue;
      try {
        const blob = await item.getType(type);
        binarios.push(new File([blob], "portapapeles", { type }));
      } catch {
        /* */
      }
    }
  }

  const htmlImages = html ? archivosDesdeHtml(html) : [];
  return combinarImagenesPortapapeles(htmlImages, binarios);
}

const labelClass = "mb-1 block text-xs font-medium text-slate-600";
const textareaClass =
  "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20";

function AuthenticatedImagePreview({
  url,
  alt,
  className = "",
}: {
  url: string;
  alt: string;
  className?: string;
}) {
  const { src, failed } = useAuthenticatedImage(url);

  if (failed) {
    return (
      <div className={`flex items-center justify-center bg-slate-100 text-xs text-slate-500 ${className}`}>
        No se pudo cargar
      </div>
    );
  }

  if (!src) {
    return (
      <div className={`flex items-center justify-center bg-slate-100 ${className}`}>
        <Loader2 size={18} className="animate-spin text-slate-400" />
      </div>
    );
  }

  return <img src={src} alt={alt} className={className} />;
}

function Field({
  label,
  children,
  className = "",
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={className}>
      <label className={labelClass}>{label}</label>
      {children}
    </div>
  );
}

export default function PdmActividadModal({
  open,
  anio,
  producto,
  secretarias,
  contratistas = [],
  canDelegate = false,
  actividadEnEdicion,
  secretariaUsuarioId,
  esSecretario,
  saving,
  onClose,
  onSave,
}: PdmActividadModalProps) {
  const [form, setForm] = useState<ActividadFormValues>(EMPTY_FORM);
  const [archivosExistentes, setArchivosExistentes] = useState<PdmEvidenciaArchivo[]>([]);
  const [imagenesLocales, setImagenesLocales] = useState<ImagenEvidenciaLocal[]>([]);
  const [formError, setFormError] = useState<string | null>(null);
  const modalFormRef = useRef<HTMLFormElement>(null);
  const pasteCaptureRef = useRef<HTMLTextAreaElement>(null);
  const imagenesLocalesRef = useRef<ImagenEvidenciaLocal[]>([]);
  const [esperandoPegado, setEsperandoPegado] = useState(false);

  const metaDisponible = useMemo(() => {
    if (actividadEnEdicion) {
      return validarMetaActividad(producto, anio, 0, actividadEnEdicion.id).disponible;
    }
    return calcularMetaDisponible(producto, anio);
  }, [actividadEnEdicion, anio, producto]);

  useEffect(() => {
    if (!open) return;
    setFormError(null);
    setImagenesLocales((prev) => {
      revocarPreviews(prev);
      return [];
    });
    if (actividadEnEdicion) {
      setForm({
        nombre: actividadEnEdicion.nombre,
        descripcion: actividadEnEdicion.descripcion || "",
        responsable_secretaria_id: actividadEnEdicion.responsable_secretaria || null,
        responsable_usuario_id: actividadEnEdicion.responsable_usuario || null,
        estado: actividadEnEdicion.estado,
        fecha_ejecucion: (actividadEnEdicion.fecha_ejecucion || "").slice(0, 10),
        meta_ejecutar: Number(actividadEnEdicion.meta_ejecutar || 0),
        evidencia_url: actividadEnEdicion.evidencia?.url_evidencia || "",
        imagenes_nuevas: [],
        archivos_eliminar: [],
      });
      setArchivosExistentes(actividadEnEdicion.evidencia?.archivos || []);
      return;
    }
    const hoy = new Date();
    const defaultFecha =
      anio === hoy.getFullYear()
        ? hoy.toISOString().slice(0, 10)
        : `${anio}-12-31`;
    setForm({
      ...EMPTY_FORM,
      responsable_secretaria_id: esSecretario ? secretariaUsuarioId || null : null,
      fecha_ejecucion: defaultFecha,
    });
    setArchivosExistentes([]);
  }, [open, actividadEnEdicion, anio, esSecretario, secretariaUsuarioId]);

  imagenesLocalesRef.current = imagenesLocales;

  useEffect(() => () => revocarPreviews(imagenesLocalesRef.current), []);

  const totalImagenes =
    archivosExistentes.filter((a) => !form.archivos_eliminar.includes(a.id)).length + imagenesLocales.length;
  const slotsDisponibles = Math.max(0, MAX_IMAGENES_EVIDENCIA - totalImagenes);

  const agregarImagenesEvidencia = useCallback(
    (selected: File[]) => {
      if (!selected.length || slotsDisponibles <= 0) return;
      const invalid = selected.map(validateEvidenciaImage).find(Boolean);
      if (invalid) {
        setFormError(invalid);
        return;
      }
      setFormError(null);
      setImagenesLocales((prev) => {
        const existentes = archivosExistentes.filter((a) => !form.archivos_eliminar.includes(a.id)).length;
        const disponibles = Math.max(0, MAX_IMAGENES_EVIDENCIA - existentes - prev.length);
        const toAdd = selected.slice(0, disponibles).map((raw, index) => {
          const file = nombreArchivoUnico(raw, prev.length + index);
          return {
            id: crypto.randomUUID(),
            file,
            previewUrl: URL.createObjectURL(file),
          };
        });
        if (!toAdd.length) return prev;
        return [...prev, ...toAdd];
      });
    },
    [archivosExistentes, form.archivos_eliminar, slotsDisponibles],
  );

  const handlePasteImagenes = useCallback(
    (e: React.ClipboardEvent) => {
      const pasted = archivosDesdePortapapeles(e.clipboardData);
      if (!pasted.length) return;
      e.preventDefault();
      setEsperandoPegado(false);
      agregarImagenesEvidencia(pasted);
    },
    [agregarImagenesEvidencia],
  );

  const pegarImagenPortapapeles = useCallback(async () => {
    if (slotsDisponibles <= 0) return;
    setFormError(null);
    try {
      const files = await archivosDesdeClipboardApi();
      if (files.length) {
        agregarImagenesEvidencia(files);
        setEsperandoPegado(false);
        return;
      }
    } catch {
      /* permiso denegado o API no disponible */
    }
    pasteCaptureRef.current?.focus();
    setEsperandoPegado(true);
    setFormError(
      "No se leyó ninguna imagen. Pulse Cmd+V (Mac) o Ctrl+V, o copie de una en una desde Excel/Word.",
    );
  }, [agregarImagenesEvidencia, slotsDisponibles]);

  useEffect(() => {
    if (!open) return;
    setEsperandoPegado(false);
    function onDocumentPaste(e: ClipboardEvent) {
      const pasted = archivosDesdePortapapeles(e.clipboardData);
      if (!pasted.length) return;
      if (!modalFormRef.current?.contains(e.target as Node)) return;
      e.preventDefault();
      e.stopPropagation();
      setEsperandoPegado(false);
      agregarImagenesEvidencia(pasted);
    }
    document.addEventListener("paste", onDocumentPaste, true);
    return () => document.removeEventListener("paste", onDocumentPaste, true);
  }, [open, agregarImagenesEvidencia]);

  const tieneEvidenciaValida = Boolean(form.evidencia_url.trim() || totalImagenes > 0);
  const canSubmit =
    form.nombre.trim().length >= 5 &&
    form.descripcion.trim().length >= 10 &&
    Boolean(form.responsable_secretaria_id) &&
    Boolean(form.fecha_ejecucion) &&
    form.meta_ejecutar > 0 &&
    form.meta_ejecutar <= metaDisponible &&
    tieneEvidenciaValida;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    const validacion = validarMetaActividad(producto, anio, form.meta_ejecutar, actividadEnEdicion?.id);
    if (!validacion.valido) {
      setFormError(validacion.mensaje);
      return;
    }
    if (!tieneEvidenciaValida) {
      setFormError("Debe proporcionar al menos una URL de evidencia o cargar imágenes.");
      return;
    }
    await onSave({
      ...form,
      imagenes_nuevas: imagenesLocales.map((img) => img.file),
    });
  }

  function quitarImagenLocal(id: string) {
    setImagenesLocales((prev) => {
      const target = prev.find((img) => img.id === id);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((img) => img.id !== id);
    });
  }

  const titulo = actividadEnEdicion ? "Editar evidencia de ejecución" : "Nueva evidencia de ejecución";

  return (
    <PdmModal
      open={open}
      wide
      headerTone="primary"
      title={`${titulo} — ${anio}`}
      onClose={onClose}
    >
      <form ref={modalFormRef} onSubmit={(e) => void handleSubmit(e)} className="space-y-5">
        {formError && <PdmAlert tone="error">{formError}</PdmAlert>}

        <PdmAlert tone="info">
          <strong>Meta disponible:</strong> {formatearNumero(metaDisponible)} {producto.unidad_medida || ""}
          {metaDisponible <= 0 && (
            <span className="mt-1 block text-amber-800">
              No hay meta disponible para este año. Verifique la programación del producto.
            </span>
          )}
        </PdmAlert>

        <PdmCard
          title={
            <span className="flex items-center gap-2">
              <ClipboardCheck size={16} />
              Información de la evidencia
            </span>
          }
        >
          <div className="space-y-4">
            <Field label="Nombre de la evidencia *">
              <input className={pdmInput}
                value={form.nombre}
                onChange={(e) => setForm((p) => ({ ...p, nombre: e.target.value }))}
                placeholder="Ej: Capacitación en gestión de proyectos"
              />
            </Field>

            <Field label="Descripción *">
              <textarea
                className={textareaClass}
                rows={3}
                value={form.descripcion}
                onChange={(e) => setForm((p) => ({ ...p, descripcion: e.target.value }))}
                placeholder="Describa la evidencia de ejecución de la meta"
              />
            </Field>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Secretaría responsable *">
                <select className={pdmSelect}
                  value={form.responsable_secretaria_id || ""}
                  disabled={esSecretario}
                  onChange={(e) =>
                    setForm((p) => ({
                      ...p,
                      responsable_secretaria_id: e.target.value ? Number(e.target.value) : null,
                    }))
                  }
                >
                  <option value="">Seleccione...</option>
                  {secretarias.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.nombre}
                    </option>
                  ))}
                </select>
              </Field>
              {canDelegate && (
                <Field label="Contratista responsable">
                  <select
                    className={pdmSelect}
                    value={form.responsable_usuario_id || ""}
                    onChange={(e) =>
                      setForm((p) => ({
                        ...p,
                        responsable_usuario_id: e.target.value ? Number(e.target.value) : null,
                      }))
                    }
                  >
                    <option value="">Sin asignar</option>
                    {contratistas.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.full_name || u.email}
                      </option>
                    ))}
                  </select>
                </Field>
              )}
              <Field label="Estado *">
                <select className={pdmSelect}
                  value={form.estado}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, estado: e.target.value as PdmActividad["estado"] }))
                  }
                >
                  <option value="PENDIENTE">Pendiente</option>
                  <option value="EN_PROGRESO">En progreso</option>
                  <option value="CANCELADA">Cancelada</option>
                  <option value="COMPLETADA">Completada</option>
                </select>
              </Field>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Fecha de ejecución *">
                <input
                  className={pdmInput}
                  type="date"
                  min={`${anio}-01-01`}
                  max={`${anio}-12-31`}
                  value={form.fecha_ejecucion}
                  onChange={(e) => setForm((p) => ({ ...p, fecha_ejecucion: e.target.value }))}
                />
              </Field>
              <Field label="Meta a ejecutar *">
                <input className={pdmInput}
                  type="number"
                  step="0.01"
                  min={0}
                  max={metaDisponible}
                  value={form.meta_ejecutar || ""}
                  onChange={(e) => setForm((p) => ({ ...p, meta_ejecutar: Number(e.target.value) }))}
                  placeholder={`Máx. ${metaDisponible}`}
                />
                <p className="mt-1 text-xs text-slate-500">{producto.unidad_medida}</p>
              </Field>
            </div>
          </div>
        </PdmCard>

        <PdmCard title="Evidencia de cumplimiento *">
          <div className="space-y-4">
            <PdmAlert tone="info">
              Obligatorio: al menos una URL externa o hasta 4 imágenes. Use el botón de pegar o Cmd+V / Ctrl+V con el
              modal abierto.
            </PdmAlert>

            <Field label="URL de evidencia externa">
              <input className={pdmInput}
                type="url"
                value={form.evidencia_url}
                onChange={(e) => setForm((p) => ({ ...p, evidencia_url: e.target.value }))}
                placeholder="https://ejemplo.com/evidencia"
              />
            </Field>

            <Field label="Imágenes (máximo 4)">
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.gif,.webp,image/png,image/jpeg,image/gif,image/webp"
                multiple
                disabled={slotsDisponibles <= 0}
                className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-blue-700"
                onChange={(e) => {
                  const selected = Array.from(e.target.files || []);
                  agregarImagenesEvidencia(selected);
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                disabled={slotsDisponibles <= 0}
                onClick={() => void pegarImagenPortapapeles()}
                className={`mt-2 w-full rounded-lg border border-dashed px-3 py-3 text-center text-xs font-medium transition select-none ${
                  slotsDisponibles > 0
                    ? "cursor-pointer border-blue-300 bg-blue-50 text-blue-800 hover:border-blue-400 hover:bg-blue-100/80"
                    : "cursor-not-allowed border-slate-200 bg-slate-50 text-slate-500"
                } ${esperandoPegado ? "ring-2 ring-blue-400" : ""}`}
              >
                {slotsDisponibles > 0 ? (
                  <>
                    Pegar imagen del portapapeles ({slotsDisponibles} restante
                    {slotsDisponibles === 1 ? "" : "s"})
                    {esperandoPegado && (
                      <span className="mt-1 block text-[11px] font-normal text-blue-700">
                        Listo: pulse Cmd+V (Mac) o Ctrl+V (Windows)
                      </span>
                    )}
                  </>
                ) : (
                  "Límite de 4 imágenes alcanzado."
                )}
              </button>
              <textarea
                ref={pasteCaptureRef}
                tabIndex={-1}
                aria-label="Capturar pegado de imágenes"
                className="pointer-events-none absolute h-px w-px opacity-0"
                readOnly
                value=""
                onPaste={handlePasteImagenes}
              />
            </Field>

            {(archivosExistentes.length > 0 || imagenesLocales.length > 0) && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {archivosExistentes.map((archivo) => {
                  if (form.archivos_eliminar.includes(archivo.id)) return null;
                  return (
                    <div key={archivo.id} className="relative overflow-hidden rounded-lg border border-slate-200">
                      <AuthenticatedImagePreview
                        url={archivo.url}
                        alt={archivo.nombre}
                        className="aspect-square w-full object-cover"
                      />
                      <button
                        type="button"
                        className="absolute right-1 top-1 rounded bg-red-600 px-1.5 py-0.5 text-xs text-white"
                        onClick={() =>
                          setForm((p) => ({
                            ...p,
                            archivos_eliminar: [...p.archivos_eliminar, archivo.id],
                          }))
                        }
                      >
                        Quitar
                      </button>
                    </div>
                  );
                })}
                {imagenesLocales.map((img, index) => (
                  <div key={img.id} className="relative overflow-hidden rounded-lg border border-slate-200">
                    <img
                      src={img.previewUrl}
                      alt={`Nueva evidencia ${index + 1}`}
                      className="aspect-square w-full object-contain bg-slate-100"
                    />
                    <button
                      type="button"
                      className="absolute right-1 top-1 rounded bg-red-600 px-1.5 py-0.5 text-xs text-white"
                      onClick={() => quitarImagenLocal(img.id)}
                    >
                      Quitar
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </PdmCard>

        <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
          <button type="button" onClick={onClose} disabled={saving} className={pdmBtnSecondary}>
            Cancelar
          </button>
          <button
            type="submit"
            disabled={!canSubmit || saving}
            className={`${pdmBtnPrimary} sm:min-w-[200px]`}
          >
            {saving ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Guardando...
              </>
            ) : (
              <>
                <CheckCircle2 size={14} />
                {actividadEnEdicion ? "Actualizar" : "Registrar"} evidencia
              </>
            )}
          </button>
        </div>
      </form>
    </PdmModal>
  );
}
