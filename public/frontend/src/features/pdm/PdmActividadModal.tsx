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
    const normalizada = src.trim().replace(/^['"]|['"]$/g, "");
    if (!normalizada.startsWith("data:image/")) return;
    const parteB64 = normalizada.split(",")[1] || "";
    const huella = `${parteB64.length}:${parteB64.slice(0, 64)}:${parteB64.slice(-32)}`;
    if (vistas.has(huella)) return;
    vistas.add(huella);
    const file = archivoDesdeDataUrl(normalizada, out.length);
    if (file) out.push(file);
  };

  const patron = /data:image\/(?:png|jpeg|jpg|gif|webp);base64,[A-Za-z0-9+/=\s]+/gi;
  const dataUrlEnHtml = html.match(patron) || [];
  dataUrlEnHtml.forEach((src) => registrarDataUrl(src));

  const vmlSrc = html.match(/(?:src|o:href)\s*=\s*["'](data:image\/[^"']+)["']/gi) || [];
  vmlSrc.forEach((fragmento) => {
    const m = fragmento.match(/data:image\/[^"'\s]+/i);
    if (m) registrarDataUrl(m[0]);
  });

  const fondos = html.match(/url\s*\(\s*['"]?(data:image\/[^)"']+)['"]?\s*\)/gi) || [];
  fondos.forEach((fragmento) => {
    const m = fragmento.match(/data:image\/[^)"'\s]+/i);
    if (m) registrarDataUrl(m[0]);
  });

  if (out.length < 2) {
    const doc = new DOMParser().parseFromString(html, "text/html");
    doc.querySelectorAll("img[src]").forEach((img) => {
      registrarDataUrl(img.getAttribute("src") || "");
    });
  }

  if (out.length < 2) {
    html.split(/<img\b/gi).slice(1).forEach((bloque) => {
      const coincidencias = bloque.match(/data:image\/(?:png|jpeg|jpg|gif|webp);base64,[A-Za-z0-9+/=\s]+/i);
      if (coincidencias) registrarDataUrl(coincidencias[0]);
    });
  }

  return out;
}

function archivosBinariosDesdeTransfer(clipboardData: DataTransfer): File[] {
  const vistas = new Set<string>();
  const out: File[] = [];

  const registrar = (raw: File | null) => {
    if (!raw?.type.startsWith("image/")) return;
    const key = `${raw.size}:${raw.lastModified}:${raw.name}:${raw.type}`;
    if (vistas.has(key)) return;
    vistas.add(key);
    out.push(raw);
  };

  for (const item of clipboardData.items) {
    if (item.kind !== "file" || !item.type.startsWith("image/")) continue;
    registrar(item.getAsFile());
  }
  Array.from(clipboardData.files).forEach((f) => registrar(f));
  return out;
}

function imagenesValidas(files: File[]): File[] {
  return files.filter((f) => !validateEvidenciaImage(f));
}

async function recortarFranja(
  bmp: ImageBitmap,
  x: number,
  y: number,
  ancho: number,
  alto: number,
  nombre: string,
): Promise<File | null> {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(ancho));
  canvas.height = Math.max(1, Math.round(alto));
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.drawImage(bmp, x, y, ancho, alto, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) return null;
  return new File([blob], nombre, { type: "image/png" });
}

/** Office/Excel suelen pegar varias fotos en un solo PNG horizontal o vertical. */
async function dividirMontajeOffice(file: File): Promise<File[]> {
  try {
    const bmp = await createImageBitmap(file);
    const { width: w, height: h } = bmp;
    if (w < 140 || h < 48) {
      bmp.close();
      return [file];
    }

    const ratio = w / h;
    const partes: File[] = [];

    if (ratio >= 1.42) {
      let columnas = Math.min(4, Math.max(2, Math.round(ratio)));
      if (Math.abs(ratio - columnas) > 0.42) {
        columnas = ratio >= 1.85 ? 2 : columnas;
      }
      const anchoCelda = w / columnas;
      if (anchoCelda >= 64) {
        for (let i = 0; i < columnas; i++) {
          const trozo = await recortarFranja(bmp, i * anchoCelda, 0, anchoCelda, h, `montaje-h-${i + 1}.png`);
          if (trozo) partes.push(trozo);
        }
      }
    } else if (ratio <= 0.72) {
      let filas = Math.min(4, Math.max(2, Math.round(1 / ratio)));
      const altoCelda = h / filas;
      if (altoCelda >= 48) {
        for (let i = 0; i < filas; i++) {
          const trozo = await recortarFranja(bmp, 0, i * altoCelda, w, altoCelda, `montaje-v-${i + 1}.png`);
          if (trozo) partes.push(trozo);
        }
      }
    }

    bmp.close();
    if (partes.length >= 2) return partes;
    return [file];
  } catch {
    return [file];
  }
}

async function separarMontajesSiHaceFalta(files: File[]): Promise<File[]> {
  if (files.length !== 1) return files;
  const partes = await dividirMontajeOffice(files[0]);
  if (partes.length <= 1) return files;
  return partes.map((f, index) => nombreArchivoUnico(f, index));
}

async function archivosDesdePortapapeles(clipboardData: DataTransfer | null): Promise<File[]> {
  if (!clipboardData) return [];
  const html = clipboardData.getData("text/html");
  const htmlImages = imagenesValidas(html ? archivosDesdeHtml(html) : []);
  const binarios = imagenesValidas(archivosBinariosDesdeTransfer(clipboardData));

  let files: File[];
  if (htmlImages.length >= 2) {
    files = htmlImages.map((f, index) => nombreArchivoUnico(f, index));
  } else if (binarios.length >= 2) {
    files = binarios.map((f, index) => nombreArchivoUnico(f, index));
  } else if (htmlImages.length === 1 && binarios.length === 0) {
    files = [nombreArchivoUnico(htmlImages[0], 0)];
  } else if (binarios.length === 1 && htmlImages.length === 0) {
    files = [nombreArchivoUnico(binarios[0], 0)];
  } else if (htmlImages.length === 1 && binarios.length === 1) {
    // Preferir HTML (suele ser mejor calidad) salvo que el binario sea claramente distinto en tamaño
    const html = htmlImages[0];
    const bin = binarios[0];
    const preferirBin = bin.size > html.size * 1.25;
    files = [nombreArchivoUnico(preferirBin ? bin : html, 0)];
  } else {
    files = [];
  }

  return separarMontajesSiHaceFalta(files);
}

function esCampoTextoEditable(target: EventTarget | null): boolean {
  if (target instanceof HTMLTextAreaElement) return true;
  if (!(target instanceof HTMLInputElement)) return false;
  return !["number", "date", "file", "checkbox", "radio", "button", "submit", "hidden"].includes(target.type);
}

/** No usar text/html a secas: Word/Excel lo envían también al pegar texto. */
function portapapelesTieneImagen(clip: DataTransfer): boolean {
  if (Array.from(clip.files).some((f) => f.type.startsWith("image/"))) return true;
  for (const item of clip.items) {
    if (item.kind === "file" && item.type.startsWith("image/")) return true;
  }
  const html = clip.getData("text/html");
  return Boolean(html && /data:image\/(?:png|jpeg|jpg|gif|webp);base64,/i.test(html));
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
  const imagenesLocalesRef = useRef<ImagenEvidenciaLocal[]>([]);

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

  useEffect(() => {
    if (!open) return;
    const enfocarModal = window.setTimeout(() => {
      modalFormRef.current?.focus({ preventScroll: true });
    }, 0);
    function onDocumentPaste(e: ClipboardEvent) {
      const clip = e.clipboardData;
      if (!clip || !portapapelesTieneImagen(clip)) return;
      if (esCampoTextoEditable(e.target) && clip.getData("text/plain").trim().length > 0) return;
      e.preventDefault();
      e.stopPropagation();
      void (async () => {
        const pasted = await archivosDesdePortapapeles(clip);
        if (pasted.length) agregarImagenesEvidencia(pasted);
      })();
    }
    document.addEventListener("paste", onDocumentPaste, true);
    return () => {
      window.clearTimeout(enfocarModal);
      document.removeEventListener("paste", onDocumentPaste, true);
    };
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
      <form
        ref={modalFormRef}
        tabIndex={-1}
        onSubmit={(e) => void handleSubmit(e)}
        className="space-y-5 outline-none focus:outline-none"
      >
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
              Obligatorio: al menos una URL externa o hasta 4 imágenes. Puede pegar con Cmd+V / Ctrl+V con el modal
              abierto.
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
              {slotsDisponibles > 0 && (
                <p className="mt-1 text-xs text-slate-500">
                  Pegue capturas con Cmd+V o Ctrl+V. Desde Excel/Word, si varias fotos quedan en una sola, el sistema
                  intentará separarlas automáticamente.
                </p>
              )}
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
