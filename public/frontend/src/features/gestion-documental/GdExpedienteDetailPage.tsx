import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Upload, ArrowLeft, ShieldCheck } from "lucide-react";
import {
  gestionDocumentalApi,
  type ExpedienteDetail,
  type IndiceElectronico,
} from "@/core/api/gestionDocumental";
import { formatApiError } from "@/core/api/errors";
import { openAuthenticatedFile } from "@/core/api/client";
import { useGdHeaderActions } from "./GdHeaderActionsContext";
import { GdBadge, GdCard, GdLoading, btnPrimary, btnSecondary, inputClass } from "./components/GdUi";

export default function GdExpedienteDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { setHeaderActions } = useGdHeaderActions();
  const uploadRef = useRef<HTMLInputElement>(null);
  const [exp, setExp] = useState<ExpedienteDetail | null>(null);
  const [indices, setIndices] = useState<IndiceElectronico[]>([]);
  const [errores, setErrores] = useState<string[] | null>(null);
  const [integridad, setIntegridad] = useState<{ integro: boolean; indice_coincide: boolean } | null>(null);
  const [firma, setFirma] = useState<{ file: File | null; ref: string }>({ file: null, ref: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([
      gestionDocumentalApi.expedientes.get(Number(id)),
      gestionDocumentalApi.expedientes.indice(Number(id)).catch(() => []),
    ])
      .then(([e, ind]) => {
        setExp(e);
        setIndices(ind);
        setError(null);
      })
      .catch((err) => setError(formatApiError(err)))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const handleUpload = useCallback(
    async (file: File) => {
      if (!exp) return;
      try {
        await gestionDocumentalApi.expedientes.uploadDocumento(exp.id, file);
        load();
      } catch (err) {
        setError(formatApiError(err));
      }
    },
    [exp, load],
  );

  const handleCerrar = useCallback(async () => {
    if (!exp) return;
    try {
      const { errores: errs } = await gestionDocumentalApi.expedientes.validarCierre(exp.id);
      setErrores(errs);
      if (errs.length) return;
      if (!confirm("Se generará el índice electrónico definitivo. Sin índice firmado el expediente queda pendiente de cierre. ¿Continuar?")) return;
      await gestionDocumentalApi.expedientes.cerrar(exp.id);
      load();
    } catch (err) {
      setError(formatApiError(err));
    }
  }, [exp, load]);

  async function firmarIndice() {
    if (!exp || !firma.file) return;
    try {
      await gestionDocumentalApi.expedientes.firmarIndice(exp.id, firma.file, firma.ref);
      setFirma({ file: null, ref: "" });
      load();
    } catch (err) {
      setError(formatApiError(err));
    }
  }

  useEffect(() => {
    setHeaderActions(
      <>
        <input
          ref={uploadRef}
          type="file"
          className="hidden"
          accept=".pdf,.doc,.docx,.xlsx,.png,.jpg"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void handleUpload(f);
            e.target.value = "";
          }}
        />
        <Link to="/gestion-documental/expedientes" className={`${btnSecondary} inline-flex gap-1`}>
          <ArrowLeft className="h-4 w-4" />
          Volver
        </Link>
        {exp?.estado === "abierto" && exp.etapa === "gestion" && (
          <>
            <button type="button" className={btnPrimary} onClick={() => uploadRef.current?.click()}>
              <Upload className="h-4 w-4" />
              Subir documento
            </button>
            <button type="button" className={btnSecondary} onClick={() => void handleCerrar()}>
              Cerrar expediente
            </button>
          </>
        )}
      </>,
    );
    return () => setHeaderActions(null);
  }, [setHeaderActions, exp, handleCerrar, handleUpload]);

  if (loading) return <GdLoading />;
  if (error && !exp) return <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>;
  if (!exp) return null;

  const definitivo = indices.find((i) => i.es_definitivo);
  const indiceActual = indices[0];
  const cerrado = exp.estado === "cerrado";

  return (
    <div className="space-y-4">
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {cerrado && (
        <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
          Expediente cerrado: no admite modificaciones ordinarias para ningún rol. Cierre {exp.fecha_cierre}.
        </div>
      )}
      <GdCard title={`${exp.codigo} — ${exp.titulo}`}>
        <div className="grid gap-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div><span className="text-slate-500">Serie:</span> {exp.serie_codigo} — {exp.serie_nombre}</div>
          <div><span className="text-slate-500">Etapa archivística:</span> {exp.etapa_label}</div>
          <div><span className="text-slate-500">Estado:</span> <GdBadge>{exp.estado_label}</GdBadge></div>
          <div><span className="text-slate-500">Soporte:</span> {exp.soporte}</div>
          <div><span className="text-slate-500">Apertura:</span> {exp.fecha_apertura ?? "—"}</div>
          <div><span className="text-slate-500">Cierre:</span> {exp.fecha_cierre ?? "—"}</div>
          <div><span className="text-slate-500">Fechas extremas:</span> {exp.fecha_extrema_inicial ?? "—"} a {exp.fecha_extrema_final ?? "—"}</div>
          <div><span className="text-slate-500">Elegible transferencia:</span> {exp.fecha_elegibilidad_transferencia ?? "—"}</div>
          <div><span className="text-slate-500">Elegible disposición final:</span> {exp.fecha_elegibilidad_disposicion ?? "—"}</div>
          {exp.disposicion_final_snapshot && (
            <div><span className="text-slate-500">Disposición (TRD al cierre):</span> {exp.disposicion_final_snapshot}</div>
          )}
          {exp.pendiente_clasificacion && (
            <div className="text-amber-700">Pendiente de clasificación archivística</div>
          )}
        </div>
        {errores && errores.length > 0 && (
          <ul className="mt-3 list-disc rounded-lg border border-amber-200 bg-amber-50 py-2 pl-8 pr-3 text-sm text-amber-900">
            {errores.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        )}
      </GdCard>

      {exp.estado === "pendiente_cierre" && (
        <GdCard title="Firma del índice electrónico — pendiente de cierre">
          <p className="mb-3 text-sm text-slate-600">
            El expediente no se cierra sin la firma del responsable autorizado. Incorpore el índice firmado con el
            mecanismo válido existente en la entidad (no se simulan firmas).
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <input type="file" onChange={(e) => setFirma({ ...firma, file: e.target.files?.[0] ?? null })} />
            <input className={inputClass} placeholder="Mecanismo de firma" value={firma.ref} onChange={(e) => setFirma({ ...firma, ref: e.target.value })} />
            <button type="button" className={btnPrimary} disabled={!firma.file || !firma.ref.trim()} onClick={() => void firmarIndice()}>
              Incorporar índice firmado y cerrar
            </button>
          </div>
        </GdCard>
      )}

      <GdCard title="Índice electrónico y hoja de control — documentos">
        <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
          {indiceActual && (
            <span>
              Índice v{indiceActual.version} {indiceActual.es_definitivo ? "(definitivo)" : "(provisional)"} · hash{" "}
              <span className="font-mono">{indiceActual.hash_indice.slice(0, 16)}…</span>
              {definitivo?.firmado && ` · firmado (${definitivo.firma_referencia})`}
            </span>
          )}
          <button
            type="button"
            className="inline-flex items-center gap-1 text-[#0e7490] hover:underline"
            onClick={() =>
              gestionDocumentalApi.expedientes
                .verificarIntegridad(exp.id)
                .then(setIntegridad)
                .catch((e) => setError(formatApiError(e)))
            }
          >
            <ShieldCheck className="h-3.5 w-3.5" /> Verificar integridad
          </button>
          {integridad && (
            <span className={integridad.integro ? "text-emerald-700" : "text-red-700"}>
              {integridad.integro ? "Íntegro" : "Se detectaron diferencias"}
            </span>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <th className="py-2 pr-3">#</th>
                <th className="py-2 pr-4">Nombre</th>
                <th className="py-2 pr-4">Tipo documental</th>
                <th className="py-2 pr-4">Origen</th>
                <th className="py-2 pr-4">SHA-256</th>
                <th className="py-2">Acción</th>
              </tr>
            </thead>
            <tbody>
              {exp.documentos.map((d) => (
                <tr key={d.id} className="border-b border-slate-100">
                  <td className="py-2 pr-3">{(d as { orden?: number }).orden ?? ""}</td>
                  <td className="py-2 pr-4">{d.nombre}</td>
                  <td className="py-2 pr-4">{d.tipo_documental}</td>
                  <td className="py-2 pr-4 text-xs text-slate-500">{(d as { storage_origen?: string }).storage_origen ?? "gd"}</td>
                  <td className="py-2 pr-4 font-mono text-xs">{d.sha256.slice(0, 16)}…</td>
                  <td className="py-2">
                    {d.archivo_url && (
                      <button type="button" className="text-[#0e7490] hover:underline" onClick={() => openAuthenticatedFile(d.archivo_url!)}>
                        Abrir
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {exp.documentos.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-slate-500">
                    Sin documentos en el expediente.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </GdCard>

      {exp.comunicaciones && exp.comunicaciones.length > 0 && (
        <GdCard title="Comunicaciones y PQRS vinculadas">
          <ul className="space-y-1 text-sm">
            {exp.comunicaciones.map((c) => (
              <li key={c.id}>
                <Link to={`/correspondencia/${c.id}`} className="font-mono text-[#0e7490] hover:underline">
                  {c.numero_radicado}
                </Link>{" "}
                — {c.asunto} <GdBadge>{c.estado}</GdBadge>
                {c.pqrs_id && (
                  <Link to={`/pqrs/${c.pqrs_id}`} className="ml-2 text-xs text-[#0e7490] hover:underline">
                    ver PQRS
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </GdCard>
      )}
    </div>
  );
}
