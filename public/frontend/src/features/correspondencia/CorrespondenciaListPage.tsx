import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import {
  ESTADO_OPTIONS,
  NATURALEZA_OPTIONS,
  correspondenciaApi,
  estadoToneClass,
  type CorrespondenciaListItem,
} from "@/core/api/correspondencia";
import { formatApiError } from "@/core/api/errors";

export function slaBadge(status: CorrespondenciaListItem["sla_status"]) {
  const map = {
    en_plazo: "bg-emerald-50 text-emerald-700",
    por_vencer: "bg-amber-50 text-amber-700",
    vencida: "bg-red-50 text-red-700",
    cerrado: "bg-slate-100 text-slate-600",
    sin_termino: "bg-slate-50 text-slate-500",
  } as const;
  const labels = {
    en_plazo: "En plazo",
    por_vencer: "Por vencer",
    vencida: "Vencida",
    cerrado: "Cerrado",
    sin_termino: "Sin término",
  } as const;
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${map[status]}`}>
      {labels[status]}
    </span>
  );
}

export function EstadoBadge({ estado, label }: { estado: string; label: string }) {
  return (
    <span className={`inline-flex whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${estadoToneClass(estado)}`}>
      {label}
    </span>
  );
}

const FILTROS_URL = ["sentido", "origen", "estado", "naturaleza", "pqrs_estado", "pqrs_abiertas", "funcionario", "search"] as const;

const CHIPS = [
  { label: "Todas", sentido: "", origen: "" },
  { label: "Entrada", sentido: "entrada", origen: "" },
  { label: "Salida", sentido: "salida", origen: "" },
  { label: "Interna", sentido: "interna", origen: "" },
  { label: "PQRS", sentido: "", origen: "pqrs" },
] as const;

/**
 * Bandeja única de la Ventanilla Única. Los filtros viven en la URL (`?sentido=`, `?origen=pqrs`,
 * `?estado=`, `?pqrs_estado=`…) y `preset` fija los de cada pestaña (pendientes, mis, seguimiento…).
 */
export default function CorrespondenciaListPage({
  preset = {},
  titulo,
  mostrarSla = true,
  conChips = false,
}: {
  preset?: Record<string, string>;
  titulo?: string;
  mostrarSla?: boolean;
  conChips?: boolean;
}) {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [items, setItems] = useState<CorrespondenciaListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState(searchParams.get("search") ?? "");
  const [error, setError] = useState<string | null>(null);
  const presetKey = JSON.stringify(preset);
  const urlKey = searchParams.toString();
  const estado = searchParams.get("estado") ?? "";
  const naturaleza = searchParams.get("naturaleza") ?? "";
  const sentidoActivo = searchParams.get("sentido") ?? "";
  const origenActivo = searchParams.get("origen") ?? "";

  function setFiltro(cambios: Record<string, string>) {
    const next = new URLSearchParams(searchParams);
    for (const [k, v] of Object.entries(cambios)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    setSearchParams(next, { replace: true });
  }

  async function load() {
    setLoading(true);
    try {
      const params: Record<string, string> = { page_size: "50", ...preset };
      for (const k of FILTROS_URL) {
        const v = searchParams.get(k);
        if (v && k !== "search") params[k] = v;
      }
      if (search.trim()) params.search = search.trim();
      const res = await correspondenciaApi.list(params);
      setItems(res.results);
      setError(null);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [search, urlKey, presetKey]);

  const filtrosExtra = [
    searchParams.get("pqrs_estado") && `Estado PQRS: ${searchParams.get("pqrs_estado")}`,
    searchParams.get("pqrs_abiertas") && "PQRS sin responder",
    searchParams.get("funcionario") && "Asignadas a un contratista",
  ].filter(Boolean) as string[];

  const cols = 7;
  return (
    <div className="space-y-4">
      {titulo && <h2 className="text-base font-semibold text-slate-800">{titulo}</h2>}
      {conChips && (
        <div className="flex flex-wrap gap-2">
          {CHIPS.map((c) => {
            const activo = sentidoActivo === c.sentido && origenActivo === c.origen;
            return (
              <button
                key={c.label}
                type="button"
                onClick={() => setFiltro({ sentido: c.sentido, origen: c.origen })}
                className={`rounded-full border px-3 py-1 text-xs font-medium ${
                  activo
                    ? "border-[#3eafd4] bg-[#3eafd4]/10 text-[#0e7490]"
                    : "border-slate-200 text-slate-600 hover:border-slate-300"
                }`}
              >
                {c.label}
              </button>
            );
          })}
          {filtrosExtra.map((f) => (
            <span key={f} className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
              {f}
            </span>
          ))}
          {filtrosExtra.length > 0 && (
            <button
              type="button"
              className="text-xs text-[#0e7490] hover:underline"
              onClick={() => setFiltro({ pqrs_estado: "", pqrs_abiertas: "", funcionario: "" })}
            >
              Quitar filtros
            </button>
          )}
        </div>
      )}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar radicado, asunto, remitente, radicado PQRS…"
            className="w-full rounded-[0.3rem] border border-slate-300 py-2 pl-10 pr-3 text-sm"
          />
        </div>
        {!preset.estado && (
          <select
            value={estado}
            onChange={(e) => setFiltro({ estado: e.target.value })}
            className="rounded-[0.3rem] border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">Todos los estados</option>
            {ESTADO_OPTIONS.filter((o) => o.value !== "anulada").map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        )}
        {sentidoActivo !== "salida" && (
          <select
            value={naturaleza}
            onChange={(e) => setFiltro({ naturaleza: e.target.value })}
            className="rounded-[0.3rem] border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">Toda naturaleza</option>
            {NATURALEZA_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        )}
      </div>

      {error && (
        <div className="rounded-[0.3rem] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="divide-y divide-slate-100 md:hidden">
          {loading && <div className="px-4 py-8 text-center text-slate-500">Cargando…</div>}
          {!loading && items.length === 0 && <div className="px-4 py-8 text-center text-slate-500">Sin radicados.</div>}
          {items.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => navigate(`/ventanilla/${r.id}`)}
              className="block w-full space-y-2 p-4 text-left hover:bg-slate-50"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="font-mono text-xs text-[#0e7490]">{r.numero_radicado}</div>
                {mostrarSla && slaBadge(r.sla_status)}
              </div>
              <div className="font-medium text-slate-800">{r.asunto}</div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
                <span>{new Date(r.fecha_radicacion).toLocaleDateString("es-CO")}</span>
                <span>{r.secretaria_nombre ?? "Sin dependencia"}</span>
                <EstadoBadge estado={r.estado} label={r.estado_label} />
              </div>
            </button>
          ))}
        </div>

        <div className="hidden overflow-x-auto md:block">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="whitespace-nowrap px-4 py-3">Radicado</th>
                <th className="whitespace-nowrap px-4 py-3">Fecha</th>
                <th className="whitespace-nowrap px-4 py-3">Asunto</th>
                <th className="whitespace-nowrap px-4 py-3">Naturaleza</th>
                <th className="whitespace-nowrap px-4 py-3">Dependencia</th>
                <th className="whitespace-nowrap px-4 py-3">Estado</th>
                {mostrarSla && <th className="whitespace-nowrap px-4 py-3">Término</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={cols} className="px-4 py-8 text-center text-slate-500">
                    Cargando…
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={cols} className="px-4 py-8 text-center text-slate-500">
                    Sin radicados.
                  </td>
                </tr>
              ) : (
                items.map((r) => (
                  <tr
                    key={r.id}
                    className="cursor-pointer hover:bg-slate-50/80"
                    onClick={() => navigate(`/ventanilla/${r.id}`)}
                  >
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-[#0e7490]">
                      <Link
                        to={`/ventanilla/${r.id}`}
                        className="hover:underline focus:outline-none"
                        onClick={(e) => e.stopPropagation()}
                      >
                        {r.numero_radicado}
                      </Link>
                      {r.pqrs_id && <span className="ml-2 rounded bg-sky-50 px-1.5 py-0.5 text-[10px] text-sky-700">PQRS</span>}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-700">
                      {new Date(r.fecha_radicacion).toLocaleDateString("es-CO")}
                    </td>
                    <td className="max-w-xs truncate px-4 py-3 text-slate-800">{r.asunto}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                      {r.naturaleza_label || <span className="text-amber-600">Por clasificar</span>}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                      {r.secretaria_nombre ?? <span className="text-amber-600">Sin distribuir</span>}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <EstadoBadge estado={r.estado} label={r.estado_label} />
                    </td>
                    {mostrarSla && <td className="whitespace-nowrap px-4 py-3">{slaBadge(r.sla_status)}</td>}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
}
