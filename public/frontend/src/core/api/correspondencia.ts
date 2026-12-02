import { api } from "@/core/api/client";
import type { PaginatedResponse } from "@/core/api/entities";

export type Sentido = "entrada" | "salida" | "interna";

export interface CorrespondenciaListItem {
  id: number;
  numero_radicado: string;
  sentido: Sentido;
  sentido_label: string;
  tipologia: string;
  tipologia_label: string;
  forma_documental: string;
  forma_documental_label: string;
  naturaleza: string;
  naturaleza_label: string;
  requiere_respuesta: "si" | "no" | "pendiente";
  tipo_termino: string;
  fecha_radicacion: string;
  fecha_recepcion: string | null;
  remitente_nombre: string;
  destinatario_nombre: string;
  asunto: string;
  canal: string;
  canal_label: string;
  secretaria: number | null;
  secretaria_nombre: string | null;
  assigned_to: number | null;
  assigned_to_nombre: string | null;
  estado: string;
  estado_label: string;
  dias_habiles_respuesta: number | null;
  fecha_vencimiento: string | null;
  sla_status: "en_plazo" | "por_vencer" | "vencida" | "cerrado" | "sin_termino";
  expediente: number | null;
  expediente_codigo: string | null;
  clasificacion_validada: boolean;
  pqrs_id: number | null;
  anonimo: boolean;
  created_at: string;
}

export interface CorrespondenciaAnexo {
  id: number;
  tipo: string;
  nombre: string;
  content_type: string;
  size: number;
  url: string | null;
  uploaded_by: number | null;
  uploaded_by_nombre: string | null;
  created_at: string;
}

export interface CorrespondenciaEvento {
  id: number;
  tipo: string;
  detalle: Record<string, unknown>;
  actor: number | null;
  actor_nombre: string | null;
  created_at: string;
}

export interface Distribucion {
  id: number;
  tipo: string;
  tipo_label: string;
  secretaria: number | null;
  secretaria_nombre: string | null;
  es_principal: boolean;
  funcionario: number | null;
  funcionario_nombre: string | null;
  justificacion: string;
  distribuido_por_nombre: string | null;
  fecha_distribucion: string;
  recibido_por_nombre: string | null;
  fecha_recepcion: string | null;
  activa: boolean;
}

export interface Envio {
  id: number;
  destinatario_nombre: string;
  destinatario_contacto: string;
  medio: string;
  medio_label: string;
  estado: "pendiente" | "enviado" | "entregado" | "no_entregado";
  estado_label: string;
  fecha_envio: string | null;
  fecha_entrega: string | null;
  evidencia_nombre: string;
  observaciones: string;
  reenvio_de: number | null;
  created_at: string;
}

export interface Relacion {
  id: number;
  origen: number;
  origen_radicado: string;
  origen_sentido: Sentido;
  destino: number;
  destino_radicado: string;
  destino_sentido: Sentido;
  tipo: string;
  tipo_label: string;
  created_at: string;
}

export interface Anulacion {
  id: number;
  numero_radicado: string;
  motivo: string;
  justificacion: string;
  solicitante_nombre: string | null;
  responsable_nombre: string | null;
  fecha: string;
  acta_nombre: string;
}

export interface CorrespondenciaDetail extends CorrespondenciaListItem {
  remitente_documento: string;
  remitente_dependencia: string;
  destinatario_documento: string;
  destinatario_dependencia: string;
  contacto_email: string;
  contacto_direccion: string;
  descripcion: string;
  numero_folios: number;
  respuesta_texto: string;
  fecha_respuesta: string | null;
  actuaciones_requeridas: string[];
  justificacion_sin_respuesta: string;
  contingencia: boolean;
  contingencia_nota: string;
  firmado: boolean;
  firma_referencia: string;
  sugerencia_ia: Record<string, unknown>;
  unidad_emisora: number | null;
  unidad_emisora_nombre: string | null;
  unidad_receptora: number | null;
  unidad_receptora_nombre: string | null;
  dependencias_apoyo: { id: number; nombre: string }[];
  created_by: number | null;
  created_by_nombre: string | null;
  updated_at: string;
  anexos: CorrespondenciaAnexo[];
  eventos: CorrespondenciaEvento[];
  distribuciones: Distribucion[];
  envios: Envio[];
  anulacion: Anulacion | null;
  relaciones: { salientes: Relacion[]; entrantes: Relacion[] };
  /** Línea de tiempo única (eventos del radicado + auditoría PQRS no reflejada). */
  historial: {
    fecha: string;
    tipo: string;
    accion: string | null;
    actor: string | null;
    texto: string;
    detalle: Record<string, unknown>;
    origen: "radicado" | "pqrs";
  }[];
}

export interface CorrespondenciaStats {
  hoy: number;
  en_tramite: number;
  vencidas: number;
  total: number;
  pendientes_clasificacion: number;
  pendientes_distribucion: number;
  anuladas: number;
  por_sentido: { entrada: number; salida: number; interna: number };
  por_estado: Record<string, number>;
}

export interface CorrespondenciaWritePayload {
  sentido: Sentido;
  forma_documental?: string;
  naturaleza?: string;
  actuaciones_requeridas?: string[];
  requiere_respuesta?: "si" | "no" | "pendiente";
  justificacion_sin_respuesta?: string;
  tipo_termino?: string;
  dias_habiles_respuesta?: number | null;
  fecha_recepcion?: string;
  contingencia?: boolean;
  contingencia_nota?: string;
  anonimo?: boolean;
  remitente_nombre?: string;
  remitente_documento?: string;
  remitente_dependencia?: string;
  destinatario_nombre?: string;
  destinatario_documento?: string;
  destinatario_dependencia?: string;
  canal: string;
  contacto_email?: string;
  contacto_direccion?: string;
  asunto: string;
  descripcion?: string;
  numero_folios?: number;
  secretaria_id?: number | null;
  assigned_to_id?: number | null;
  unidad_emisora_id?: number | null;
  unidad_receptora_id?: number | null;
  firmado?: boolean;
  firma_referencia?: string;
}

export interface ActoAdministrativo {
  id: number;
  tipo: string;
  tipo_label: string;
  tipo_otro: string;
  numero: string;
  anio: number;
  consecutivo: number;
  fecha: string;
  oficina_responsable: number | null;
  oficina_nombre: string | null;
  descripcion: string;
  documento_nombre: string;
  expediente: number | null;
  expediente_codigo: string | null;
  correspondencia: number | null;
  radicado_remision: string | null;
  notificaciones: {
    id: number;
    fecha: string;
    medio: string;
    destinatario: string;
    observaciones: string;
    evidencia_nombre: string;
  }[];
  created_at: string;
}

export const FORMA_DOCUMENTAL_OPTIONS = [
  { value: "oficio", label: "Oficio" },
  { value: "memorando", label: "Memorando" },
  { value: "circular", label: "Circular" },
  { value: "carta", label: "Carta" },
  { value: "formulario", label: "Formulario" },
  { value: "correo_electronico", label: "Correo electrónico" },
  { value: "otro", label: "Otro" },
] as const;

export const NATURALEZA_OPTIONS = [
  { value: "peticion_interes_general", label: "Petición de interés general" },
  { value: "peticion_interes_particular", label: "Petición de interés particular" },
  { value: "solicitud_informacion", label: "Solicitud de información" },
  { value: "solicitud_documentos", label: "Solicitud de documentos" },
  { value: "consulta", label: "Consulta" },
  { value: "queja", label: "Queja" },
  { value: "reclamo", label: "Reclamo" },
  { value: "sugerencia", label: "Sugerencia" },
  { value: "denuncia", label: "Denuncia" },
  { value: "felicitacion", label: "Felicitación" },
  { value: "requerimiento_institucional", label: "Requerimiento institucional" },
  { value: "requerimiento_judicial", label: "Requerimiento judicial" },
  { value: "notificacion", label: "Notificación" },
  { value: "invitacion", label: "Invitación" },
  { value: "comunicacion_informativa", label: "Comunicación informativa" },
  { value: "remision_documentos", label: "Remisión de documentos" },
  { value: "otra_comunicacion_oficial", label: "Otra comunicación oficial" },
] as const;

export const ACTUACION_OPTIONS = [
  { value: "conocimiento", label: "Para conocimiento" },
  { value: "respuesta", label: "Para respuesta" },
  { value: "cumplimiento", label: "Para cumplimiento" },
  { value: "actuacion_administrativa", label: "Para actuación administrativa" },
  { value: "traslado_competencia", label: "Para traslado por competencia" },
  { value: "incorporacion_documental", label: "Para incorporación documental" },
] as const;

export const RESPUESTA_OPTIONS = [
  { value: "si", label: "Sí" },
  { value: "no", label: "No" },
  { value: "pendiente", label: "Pendiente de determinar" },
] as const;

export const TIPO_TERMINO_OPTIONS = [
  { value: "legal", label: "Término legal" },
  { value: "especial", label: "Término especial" },
  { value: "administrativo", label: "Término administrativo" },
  { value: "sin_termino", label: "Sin término de respuesta" },
] as const;

export const TIPOLOGIA_OPTIONS = [
  { value: "oficio", label: "Oficio" },
  { value: "memorando", label: "Memorando" },
  { value: "circular", label: "Circular" },
  { value: "derecho_peticion", label: "Derecho de petición" },
  { value: "remision", label: "Remisión" },
  { value: "otro", label: "Otro" },
] as const;

export const CANAL_OPTIONS = [
  { value: "presencial", label: "Presencial" },
  { value: "fisico", label: "Correspondencia física" },
  { value: "correo", label: "Correo electrónico" },
  { value: "portal_web", label: "Portal web" },
  { value: "formulario", label: "Formulario electrónico" },
  { value: "sede_electronica", label: "Sede electrónica" },
  { value: "verbal", label: "Verbal" },
  { value: "otro", label: "Otro canal institucional" },
] as const;

export const MEDIO_ENVIO_OPTIONS = [
  { value: "correo_electronico", label: "Correo electrónico" },
  { value: "correo_fisico", label: "Correo físico / mensajería" },
  { value: "entrega_personal", label: "Entrega personal" },
  { value: "portal", label: "Portal / sede electrónica" },
  { value: "otro", label: "Otro" },
] as const;

export const TIPO_RELACION_OPTIONS = [
  { value: "respuesta_definitiva", label: "Respuesta definitiva" },
  { value: "respuesta_parcial", label: "Respuesta parcial" },
  { value: "respuesta_complementaria", label: "Respuesta complementaria" },
  { value: "relacionada", label: "Relacionada" },
] as const;

export const MAX_ARCHIVOS_CORRESPONDENCIA = 4;
export const MAX_FILE_SIZE_MB_CORR = 10;

export const ESTADO_OPTIONS = [
  { value: "radicada", label: "Radicada" },
  { value: "pendiente_clasificacion", label: "Pendiente de clasificación" },
  { value: "pendiente_distribucion", label: "Pendiente de distribución" },
  { value: "distribuida", label: "Distribuida" },
  { value: "asignada", label: "Asignada" },
  { value: "en_tramite", label: "En trámite" },
  { value: "pendiente_informacion", label: "Pendiente de información" },
  { value: "en_elaboracion_respuesta", label: "En elaboración de respuesta" },
  { value: "en_revision", label: "En revisión" },
  { value: "pendiente_firma", label: "Pendiente de firma" },
  { value: "respondida", label: "Respondida" },
  { value: "gestionada_sin_respuesta", label: "Gestionada sin respuesta" },
  { value: "finalizada", label: "Finalizada" },
  { value: "anulada", label: "Anulada" },
  { value: "cerrada", label: "Cerrada (histórico)" },
  { value: "archivada", label: "Archivada (histórico)" },
] as const;

/** Estados que el usuario puede fijar manualmente (los demás los gestiona el sistema). */
export const ESTADOS_MANUALES = ESTADO_OPTIONS.filter(
  (e) =>
    !["pendiente_clasificacion", "pendiente_distribucion", "anulada", "cerrada", "archivada"].includes(e.value),
);

const ESTADO_TONE: Record<string, string> = {
  radicada: "bg-slate-100 text-slate-700 ring-slate-200",
  pendiente_clasificacion: "bg-amber-50 text-amber-800 ring-amber-200",
  pendiente_distribucion: "bg-amber-50 text-amber-800 ring-amber-200",
  distribuida: "bg-sky-50 text-sky-800 ring-sky-200",
  asignada: "bg-sky-50 text-sky-800 ring-sky-200",
  en_tramite: "bg-indigo-50 text-indigo-800 ring-indigo-200",
  pendiente_informacion: "bg-orange-50 text-orange-800 ring-orange-200",
  en_elaboracion_respuesta: "bg-violet-50 text-violet-800 ring-violet-200",
  en_revision: "bg-violet-50 text-violet-800 ring-violet-200",
  pendiente_firma: "bg-fuchsia-50 text-fuchsia-800 ring-fuchsia-200",
  respondida: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  gestionada_sin_respuesta: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  finalizada: "bg-slate-200 text-slate-800 ring-slate-300",
  anulada: "bg-rose-50 text-rose-800 ring-rose-200 line-through",
  cerrada: "bg-slate-200 text-slate-800 ring-slate-300",
  archivada: "bg-slate-200 text-slate-800 ring-slate-300",
};

export function estadoToneClass(estado: string): string {
  return ESTADO_TONE[estado] ?? "bg-slate-100 text-slate-700 ring-slate-200";
}

function parsePaginated<T>(data: T[] | PaginatedResponse<T>): PaginatedResponse<T> {
  if (Array.isArray(data)) {
    return { count: data.length, next: null, previous: null, results: data };
  }
  return data;
}

export const correspondenciaApi = {
  stats: (params?: Record<string, string>) =>
    api.get<CorrespondenciaStats>("/correspondencia/stats/", { params }).then((r) => r.data),
  list: (params?: Record<string, string | number>) =>
    api
      .get<CorrespondenciaListItem[] | PaginatedResponse<CorrespondenciaListItem>>(
        "/correspondencia/",
        { params },
      )
      .then((r) => parsePaginated(r.data)),
  get: (id: number) =>
    api.get<CorrespondenciaDetail>(`/correspondencia/${id}/`).then((r) => r.data),
  create: (payload: CorrespondenciaWritePayload) =>
    api.post<CorrespondenciaDetail>("/correspondencia/", payload).then((r) => r.data),
  /** Rectificación de metadatos (el número y el sentido no se modifican). */
  rectificar: (id: number, payload: Record<string, unknown> & { justificacion: string }) =>
    api.patch<CorrespondenciaDetail>(`/correspondencia/${id}/`, payload).then((r) => r.data),
  createWithFiles: (payload: CorrespondenciaWritePayload, files: File[]) => {
    const fd = new FormData();
    Object.entries(payload).forEach(([k, v]) => {
      if (v === undefined || v === null) return;
      if (Array.isArray(v)) v.forEach((item) => fd.append(k, String(item)));
      else fd.append(k, String(v));
    });
    files.slice(0, MAX_ARCHIVOS_CORRESPONDENCIA).forEach((f) => fd.append("archivos", f));
    return api
      .post<CorrespondenciaDetail>("/correspondencia/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  responder: (id: number, respuesta_texto: string) =>
    api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/responder/`, { respuesta_texto })
      .then((r) => r.data),
  cerrar: (id: number) =>
    api.post<CorrespondenciaDetail>(`/correspondencia/${id}/cerrar/`).then((r) => r.data),
  cambiarEstado: (id: number, estado: string, justificacion?: string) =>
    api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/cambiar-estado/`, { estado, justificacion })
      .then((r) => r.data),
  asignar: (
    id: number,
    payload: { secretaria_id: number; assigned_to_id?: number | null; justificacion?: string },
  ) =>
    api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/asignar/`, payload)
      .then((r) => r.data),
  clasificar: (
    id: number,
    payload: {
      naturaleza: string;
      forma_documental?: string;
      actuaciones_requeridas?: string[];
      requiere_respuesta: string;
      justificacion_sin_respuesta?: string;
    },
  ) => api.post<CorrespondenciaDetail>(`/correspondencia/${id}/clasificar/`, payload).then((r) => r.data),
  validarClasificacion: (id: number) =>
    api.post<CorrespondenciaDetail>(`/correspondencia/${id}/validar-clasificacion/`).then((r) => r.data),
  distribuir: (
    id: number,
    payload: {
      secretaria_id: number;
      apoyo_ids?: number[];
      assigned_to_id?: number | null;
      justificacion?: string;
    },
  ) => api.post<CorrespondenciaDetail>(`/correspondencia/${id}/distribuir/`, payload).then((r) => r.data),
  delegar: (id: number, payload: { assigned_to_id: number; justificacion: string }) =>
    api.post<CorrespondenciaDetail>(`/correspondencia/${id}/delegar/`, payload).then((r) => r.data),
  recibir: (id: number) =>
    api.post<CorrespondenciaDetail>(`/correspondencia/${id}/recibir/`).then((r) => r.data),
  termino: (
    id: number,
    payload: { tipo_termino: string; dias_habiles_respuesta?: number | null; justificacion: string },
  ) => api.post<CorrespondenciaDetail>(`/correspondencia/${id}/termino/`, payload).then((r) => r.data),
  radicarSalida: (
    id: number,
    payload: {
      tipo_relacion: string;
      firmado: boolean;
      firma_referencia?: string;
      asunto?: string;
      descripcion?: string;
      canal?: string;
    },
    files: File[] = [],
  ) => {
    const fd = new FormData();
    Object.entries(payload).forEach(([k, v]) => {
      if (v !== undefined && v !== null) fd.append(k, String(v));
    });
    files.slice(0, MAX_ARCHIVOS_CORRESPONDENCIA).forEach((f) => fd.append("archivos", f));
    return api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/radicar-salida/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  relacionar: (id: number, destino_id: number, tipo: string) =>
    api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/relacionar/`, { destino_id, tipo })
      .then((r) => r.data),
  registrarEnvio: (id: number, envioId: number, medio: string, observaciones?: string, evidencia?: File) => {
    const fd = new FormData();
    fd.append("medio", medio);
    if (observaciones) fd.append("observaciones", observaciones);
    if (evidencia) fd.append("evidencia", evidencia);
    return api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/envios/${envioId}/registrar/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  registrarEntrega: (
    id: number,
    envioId: number,
    entregado: boolean,
    observaciones?: string,
    evidencia?: File,
  ) => {
    const fd = new FormData();
    fd.append("entregado", String(entregado));
    if (observaciones) fd.append("observaciones", observaciones);
    if (evidencia) fd.append("evidencia", evidencia);
    return api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/envios/${envioId}/entrega/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  reenviar: (id: number, envioId: number, destinatario_contacto?: string) =>
    api
      .post<Envio>(`/correspondencia/${id}/envios/${envioId}/reenviar/`, { destinatario_contacto })
      .then((r) => r.data),
  anular: (id: number, payload: { motivo: string; justificacion: string; acta: File }) => {
    const fd = new FormData();
    fd.append("motivo", payload.motivo);
    fd.append("justificacion", payload.justificacion);
    fd.append("acta", payload.acta);
    return api
      .post<CorrespondenciaDetail>(`/correspondencia/${id}/anular/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  vincularExpediente: (
    id: number,
    payload:
      | { expediente_id: number }
      | { crear_serie_id: number; crear_titulo: string; crear_unidad_id?: number | null },
  ) => api.post<CorrespondenciaDetail>(`/correspondencia/${id}/expediente/`, payload).then((r) => r.data),
  uploadAnexo: (id: number, file: File, tipo: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("tipo", tipo);
    return api
      .post<CorrespondenciaAnexo>(`/correspondencia/${id}/anexos/`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  deleteAnexo: (id: number, anexoId: number) =>
    api.delete(`/correspondencia/${id}/anexos/${anexoId}/`),
  exportUrl: (params?: Record<string, string>) => {
    const qs = new URLSearchParams(params).toString();
    const base = import.meta.env.VITE_API_URL || "/api/v1";
    return `${base}/correspondencia/export/${qs ? `?${qs}` : ""}`;
  },

  actos: {
    list: (params?: Record<string, string | number>) =>
      api
        .get<ActoAdministrativo[] | PaginatedResponse<ActoAdministrativo>>("/correspondencia/actos/", {
          params,
        })
        .then((r) => parsePaginated(r.data)),
    create: (payload: Record<string, string | number | null | undefined>, documento?: File) => {
      const fd = new FormData();
      Object.entries(payload).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") fd.append(k, String(v));
      });
      if (documento) fd.append("documento", documento);
      return api
        .post<ActoAdministrativo>("/correspondencia/actos/", fd, {
          headers: { "Content-Type": "multipart/form-data" },
        })
        .then((r) => r.data);
    },
    notificar: (
      id: number,
      payload: { medio?: string; destinatario?: string; observaciones?: string },
      evidencia?: File,
    ) => {
      const fd = new FormData();
      Object.entries(payload).forEach(([k, v]) => {
        if (v) fd.append(k, v);
      });
      if (evidencia) fd.append("evidencia", evidencia);
      return api
        .post(`/correspondencia/actos/${id}/notificar/`, fd, {
          headers: { "Content-Type": "multipart/form-data" },
        })
        .then((r) => r.data);
    },
  },
};
