import { api } from "./client";

function downloadBlob(data: Blob, filename: string) {
  const url = URL.createObjectURL(data);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export interface GdStats {
  instrumentos_total: number;
  instrumentos_vigentes: number;
  por_estado_instrumento: Record<string, number>;
  expedientes_total: number;
  expedientes_abiertos: number;
  por_etapa: Record<string, number>;
  series_total: number;
  fuid_registros: number;
  transferencias_pendientes: number;
  retencion_vencida: number;
  trd_vigente: boolean;
  ccd_vigente: boolean;
  pgd_vigente: boolean;
  procesos_pgd: { key: string; label: string; desc: string; avance: number }[];
}

export interface InstrumentoArchivistico {
  id: number;
  tipo: string;
  tipo_label: string;
  vigencia: number;
  version: string;
  estado: string;
  estado_label: string;
  titulo: string;
  codigo_rusd: string;
  nombre_archivo: string;
  archivo_url: string | null;
  size: number;
  fecha_convalidacion: string | null;
  acta_comite?: string;
  fecha_aprobacion_comite?: string | null;
  fecha_inscripcion_rusd?: string | null;
  fecha_publicacion?: string | null;
  version_anterior?: number | null;
  vigente_desde?: string | null;
  vigente_hasta?: string | null;
  notas?: string;
  updated_at: string;
}

export interface SerieDocumental {
  id: number;
  codigo: string;
  nombre: string;
  es_subserie: boolean;
  parent: number | null;
  parent_codigo: string;
  unidad: number | null;
  unidad_nombre: string;
  tipos_documentales: string[];
  retencion_gestion_anios: number;
  retencion_central_anios: number;
  disposicion_final: string;
  disposicion_label: string;
  procedimiento: string;
  instrumento: number | null;
  is_active: boolean;
}

export interface ExpedienteListItem {
  id: number;
  codigo: string;
  titulo: string;
  serie: number;
  serie_codigo: string;
  serie_nombre: string;
  secretaria: number | null;
  secretaria_nombre: string;
  etapa: string;
  etapa_label: string;
  estado: string;
  estado_label: string;
  soporte: string;
  fecha_extrema_inicial: string | null;
  fecha_extrema_final: string | null;
  folios: number;
  documentos_count: number;
  updated_at: string;
}

export interface DocumentoExpediente {
  id: number;
  nombre: string;
  tipo_documental: string;
  archivo_url: string | null;
  content_type: string;
  size: number;
  sha256: string;
  version: number;
  folio_inicio: number | null;
  folio_fin: number | null;
  fecha_documento: string | null;
  uploaded_by_nombre: string;
  created_at: string;
}

export interface ExpedienteDetail extends ExpedienteListItem {
  unidad: number | null;
  responsable: number | null;
  notas: string;
  fecha_apertura?: string | null;
  fecha_cierre?: string | null;
  fecha_elegibilidad_transferencia?: string | null;
  fecha_elegibilidad_disposicion?: string | null;
  pendiente_clasificacion?: boolean;
  ubicacion?: string;
  caja?: string;
  carpeta?: string;
  metadatos?: Record<string, unknown>;
  retencion_gestion_anios?: number | null;
  retencion_central_anios?: number | null;
  disposicion_final_snapshot?: string;
  trd_instrumento?: number | null;
  documentos: DocumentoExpediente[];
  comunicaciones?: {
    id: number;
    numero_radicado: string;
    sentido: string;
    asunto: string;
    estado: string;
    pqrs_id: number | null;
  }[];
  created_at: string;
}

export interface IndiceElectronico {
  id: number;
  version: number;
  es_definitivo: boolean;
  items: {
    id: number;
    orden: number;
    nombre: string;
    tipo_documental: string;
    fecha_documento: string | null;
    formato: string;
    tamano: number;
    sha256: string;
    referencia: string;
  }[];
  hash_indice: string;
  generado_at: string;
  firmado: boolean;
  firma_referencia: string;
  nombre_firmado: string;
  fecha_firma: string | null;
}

export interface UnidadAdministrativa {
  id: number;
  codigo: string;
  nombre: string;
  secretaria: number | null;
  secretaria_nombre: string;
  parent: number | null;
  tipo_nivel: string;
  is_active: boolean;
}

export interface Disposicion {
  id: number;
  disposicion_final: string;
  disposicion_label: string;
  acta: string;
  notas: string;
  estado: string;
  codigo_rusd: string;
  fecha_publicacion_inicio: string | null;
  fecha_publicacion_fin: string | null;
  observaciones_ciudadanas: { fecha: string; autor: string; texto: string; resuelta: boolean; respuesta?: string }[];
  conceptos_tecnicos: { fecha: string; entidad: string; texto: string }[];
  suspendida_motivo: string;
  fecha_aprobacion_comite: string | null;
  acta_comite: string;
  evidencias: { tipo: string; nombre: string; fecha: string }[];
  created_at: string;
}

export interface PlanTransferencia {
  id: number;
  anio: number;
  notas: string;
  expedientes_count: number;
}

export interface CandidatoRetencion {
  id: number;
  codigo: string;
  titulo: string;
  etapa: string;
  fecha_cierre: string;
  fecha_elegibilidad_transferencia: string;
  fecha_elegibilidad_disposicion: string;
  retencion_gestion_anios: number;
  retencion_central_anios: number;
  disposicion_final: string;
  accion_sugerida: string;
}

export interface FuidRegistro {
  id: number;
  expediente: number | null;
  expediente_codigo: string;
  codigo: string;
  serie_nombre: string;
  subserie_nombre: string;
  unidad_documental: string;
  fecha_inicial: string | null;
  fecha_final: string | null;
  soporte_fisico: boolean;
  soporte_electronico: boolean;
  caja: string;
  carpeta: string;
  tomo: string;
  folios: number;
  ubicacion: string;
  notas: string;
  created_at: string;
}

export interface Transferencia {
  id: number;
  tipo: string;
  tipo_label: string;
  estado: string;
  estado_label: string;
  acta: string;
  nombre_acta?: string;
  entregado_por?: string;
  recibido_por?: string;
  expedientes_count: number;
  ejecutada_at: string | null;
  notas: string;
  created_at: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

function qs(params: Record<string, string | number | boolean | undefined>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

export const gestionDocumentalApi = {
  stats: () => api.get<GdStats>("/gestion-documental/stats/").then((r) => r.data),

  instrumentos: {
    list: (params: Record<string, string | number | undefined> = {}) =>
      api.get<Paginated<InstrumentoArchivistico>>(`/gestion-documental/instrumentos/${qs(params)}`).then((r) => r.data),
    create: (data: Partial<InstrumentoArchivistico>) =>
      api.post<InstrumentoArchivistico>("/gestion-documental/instrumentos/", data).then((r) => r.data),
    update: (id: number, data: Partial<InstrumentoArchivistico>) =>
      api.patch<InstrumentoArchivistico>(`/gestion-documental/instrumentos/${id}/`, data).then((r) => r.data),
    uploadArchivo: (id: number, file: File) => {
      const fd = new FormData();
      fd.append("archivo", file);
      return api
        .post<InstrumentoArchivistico>(`/gestion-documental/instrumentos/${id}/archivo/`, fd)
        .then((r) => r.data);
    },
    nuevaVersion: (id: number) =>
      api
        .post<InstrumentoArchivistico>(`/gestion-documental/instrumentos/${id}/nueva-version/`)
        .then((r) => r.data),
  },

  unidades: {
    list: () =>
      api
        .get<Paginated<UnidadAdministrativa> | UnidadAdministrativa[]>("/gestion-documental/unidades/?page_size=200")
        .then((r) => (Array.isArray(r.data) ? r.data : r.data.results)),
  },

  series: {
    list: (params: Record<string, string | number | boolean | undefined> = {}) =>
      api.get<Paginated<SerieDocumental>>(`/gestion-documental/series/${qs(params)}`).then((r) => r.data),
    create: (data: Partial<SerieDocumental>) =>
      api.post<SerieDocumental>("/gestion-documental/series/", data).then((r) => r.data),
    update: (id: number, data: Partial<SerieDocumental>) =>
      api.patch<SerieDocumental>(`/gestion-documental/series/${id}/`, data).then((r) => r.data),
    importar: (file: File, instrumentoId?: number) => {
      const fd = new FormData();
      fd.append("archivo", file);
      if (instrumentoId) fd.append("instrumento_id", String(instrumentoId));
      return api.post<{ created: number; updated: number }>("/gestion-documental/series/importar/", fd).then((r) => r.data);
    },
  },

  expedientes: {
    list: (params: Record<string, string | number | undefined> = {}) =>
      api.get<Paginated<ExpedienteListItem>>(`/gestion-documental/expedientes/${qs(params)}`).then((r) => r.data),
    get: (id: number) =>
      api.get<ExpedienteDetail>(`/gestion-documental/expedientes/${id}/`).then((r) => r.data),
    create: (data: Record<string, unknown>) =>
      api.post<ExpedienteDetail>("/gestion-documental/expedientes/", data).then((r) => r.data),
    uploadDocumento: (id: number, file: File, meta?: Record<string, string>) => {
      const fd = new FormData();
      fd.append("archivo", file);
      if (meta) {
        for (const [k, v] of Object.entries(meta)) fd.append(k, v);
      }
      return api
        .post<DocumentoExpediente>(`/gestion-documental/expedientes/${id}/documentos/`, fd)
        .then((r) => r.data);
    },
    cerrar: (id: number) =>
      api.post<ExpedienteDetail>(`/gestion-documental/expedientes/${id}/cerrar/`).then((r) => r.data),
    validarCierre: (id: number) =>
      api
        .get<{ puede_cerrar: boolean; errores: string[] }>(`/gestion-documental/expedientes/${id}/validar-cierre/`)
        .then((r) => r.data),
    indice: (id: number) =>
      api.get<IndiceElectronico[]>(`/gestion-documental/expedientes/${id}/indice/`).then((r) => r.data),
    firmarIndice: (id: number, file: File, firma_referencia: string) => {
      const fd = new FormData();
      fd.append("archivo", file);
      fd.append("firma_referencia", firma_referencia);
      return api
        .post<ExpedienteDetail>(`/gestion-documental/expedientes/${id}/firmar-indice/`, fd)
        .then((r) => r.data);
    },
    verificarIntegridad: (id: number) =>
      api
        .get<{
          integro: boolean;
          indice_coincide: boolean;
          documentos: { id: number; nombre: string; ok: boolean }[];
        }>(`/gestion-documental/expedientes/${id}/verificar-integridad/`)
        .then((r) => r.data),
  },

  candidatos: () =>
    api
      .get<{ candidatos: CandidatoRetencion[]; total: number }>("/gestion-documental/export/candidatos-disposicion/")
      .then((r) => r.data),

  disposiciones: {
    list: () =>
      api
        .get<Paginated<Disposicion> | Disposicion[]>("/gestion-documental/disposiciones/")
        .then((r) => (Array.isArray(r.data) ? r.data : r.data.results)),
    create: (data: { disposicion_final: string; acta?: string; notas?: string; expediente_ids: number[] }) =>
      api.post<Disposicion>("/gestion-documental/disposiciones/", data).then((r) => r.data),
    publicar: (id: number, body: { codigo_rusd?: string; fecha_inicio?: string }) =>
      api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/publicar/`, body).then((r) => r.data),
    inventario: (id: number, file: File) => {
      const fd = new FormData();
      fd.append("archivo", file);
      return api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/inventario/`, fd).then((r) => r.data);
    },
    observacion: (id: number, body: { autor?: string; texto?: string; resolver?: number; respuesta?: string }) =>
      api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/observaciones/`, body).then((r) => r.data),
    concepto: (id: number, body: { entidad: string; texto: string }) =>
      api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/conceptos/`, body).then((r) => r.data),
    suspender: (id: number, motivo: string) =>
      api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/suspender/`, { motivo }).then((r) => r.data),
    aprobarComite: (id: number, body: { acta: string; fecha?: string }) =>
      api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/aprobar-comite/`, body).then((r) => r.data),
    actaFirmada: (id: number, file: File) => {
      const fd = new FormData();
      fd.append("archivo", file);
      return api.post<Disposicion>(`/gestion-documental/disposiciones/${id}/acta-firmada/`, fd).then((r) => r.data);
    },
  },

  planTransferencias: {
    list: () =>
      api
        .get<Paginated<PlanTransferencia> | PlanTransferencia[]>("/gestion-documental/plan-transferencias/")
        .then((r) => (Array.isArray(r.data) ? r.data : r.data.results)),
    create: (data: { anio: number; notas?: string; expediente_ids: number[] }) =>
      api.post<PlanTransferencia>("/gestion-documental/plan-transferencias/", data).then((r) => r.data),
  },

  fuid: {
    list: (params: Record<string, string | number | undefined> = {}) =>
      api.get<Paginated<FuidRegistro>>(`/gestion-documental/fuid/${qs(params)}`).then((r) => r.data),
    generarDesdeExpedientes: () =>
      api.post<{ created: number }>("/gestion-documental/fuid/generar-desde-expedientes/").then((r) => r.data),
  },

  transferencias: {
    list: (params: Record<string, string | number | undefined> = {}) =>
      api.get<Paginated<Transferencia>>(`/gestion-documental/transferencias/${qs(params)}`).then((r) => r.data),
    create: (data: {
      tipo: string;
      acta?: string;
      notas?: string;
      entregado_por?: string;
      recibido_por?: string;
      expediente_ids?: number[];
    }) => api.post<Transferencia>("/gestion-documental/transferencias/", data).then((r) => r.data),
    validar: (id: number) =>
      api
        .get<{ puede_ejecutar: boolean; errores: string[] }>(`/gestion-documental/transferencias/${id}/validar/`)
        .then((r) => r.data),
    subirActa: (id: number, file: File) => {
      const fd = new FormData();
      fd.append("archivo", file);
      return api.post<Transferencia>(`/gestion-documental/transferencias/${id}/acta/`, fd).then((r) => r.data);
    },
    ejecutar: (id: number) =>
      api.post<Transferencia>(`/gestion-documental/transferencias/${id}/ejecutar/`).then((r) => r.data),
  },

  exportExcel: async (tipo: "fuid" | "trd" | "transferencias") => {
    const resp = await api.get(`/gestion-documental/export/${qs({ tipo })}`, { responseType: "blob" });
    const filename =
      tipo === "trd" ? "TRD.xlsx" : tipo === "transferencias" ? "Transferencias.xlsx" : "FUID.xlsx";
    downloadBlob(resp.data as Blob, filename);
  },
};
