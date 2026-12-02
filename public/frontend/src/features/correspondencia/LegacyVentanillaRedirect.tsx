import { Navigate, useLocation } from "react-router-dom";

/** Traduce las URL de los módulos PQRS y Correspondencia (ya fusionados) a /ventanilla. */
export function legacyTarget(pathname: string, search: string): string {
  const q = new URLSearchParams(search);
  const parts = pathname.replace(/\/+$/, "").split("/").filter(Boolean);
  const [root, a, b] = parts;

  if (root === "dashboard") return "/ventanilla/resumen";
  if (root === "informes") return "/ventanilla/informes";

  if (root === "correspondencia") {
    if (!a) return "/ventanilla/resumen";
    if (a === "ventanilla" || a === "todas") return "/ventanilla";
    if (a === "entrada") return "/ventanilla?sentido=entrada";
    if (a === "salida") return "/ventanilla?sentido=salida";
    if (a === "internas") return "/ventanilla?sentido=interna";
    return `/ventanilla/${[a, b].filter(Boolean).join("/")}${search}`;
  }

  // root === "pqrs"
  if (!a) {
    const id = q.get("id");
    if (id && /^\d+$/.test(id)) return `/ventanilla/pqrs/${id}`;
    if (q.get("nueva") === "1") return "/ventanilla/pqrs/nueva";
    return "/ventanilla/resumen";
  }
  if (a === "solicitudes") {
    const out = new URLSearchParams({ origen: "pqrs" });
    const estado = q.get("estado");
    if (estado) out.set("pqrs_estado", estado);
    if (q.get("filtro") === "pendientes") out.set("pqrs_abiertas", "true");
    const contratista = q.get("contratista");
    if (contratista) out.set("funcionario", contratista);
    return `/ventanilla?${out.toString()}`;
  }
  if (a === "nueva") return "/ventanilla/pqrs/nueva";
  if (a === "informes") return "/ventanilla/informes";
  if (b === "editar") return `/ventanilla/pqrs/${a}/editar`;
  return `/ventanilla/pqrs/${a}`;
}

export default function LegacyVentanillaRedirect() {
  const { pathname, search } = useLocation();
  return <Navigate to={legacyTarget(pathname, search)} replace />;
}
