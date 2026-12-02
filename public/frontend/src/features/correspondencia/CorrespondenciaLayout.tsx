import { lazy, Suspense } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Ban,
  ClipboardList,
  FileSignature,
  LayoutDashboard,
  Mail,
  MailPlus,
  Radar,
  UserCheck,
} from "lucide-react";
import { canAccess, PERM, primaryRole, useAuthStore } from "@/core/auth/store";
import { PqrsHeaderActionsProvider, usePqrsHeaderActions } from "@/features/pqrs/PqrsHeaderActionsContext";
import PqrsGmailConnectButton from "@/features/pqrs/PqrsGmailConnectButton";

const ModuleAIAlertsBanner = lazy(() => import("@/components/ai/ModuleAIAlertsBanner"));
const PqrsAICommandBar = lazy(() => import("@/components/ai/PqrsAICommandBar"));

const TABS_OPERADOR = [
  { to: "/ventanilla", end: true, label: "Ventanilla Única", icon: MailPlus },
  { to: "/ventanilla/resumen", end: false, label: "Resumen", icon: LayoutDashboard },
  { to: "/ventanilla/pendientes", end: false, label: "Por clasificar / distribuir", icon: ClipboardList },
  { to: "/ventanilla/mis", end: false, label: "Mis comunicaciones", icon: UserCheck },
  { to: "/ventanilla/seguimiento", end: false, label: "Seguimiento", icon: Radar },
  { to: "/ventanilla/actos", end: false, label: "Actos administrativos", icon: FileSignature },
  { to: "/ventanilla/anuladas", end: false, label: "Anuladas", icon: Ban },
  { to: "/ventanilla/informes", end: false, label: "Informes", icon: BarChart3 },
] as const;

const SUBTITULOS: [string, string][] = [
  ["/ventanilla/resumen", "Indicadores de radicación y de solicitudes ciudadanas"],
  ["/ventanilla/pendientes", "Pendientes de clasificación y distribución"],
  ["/ventanilla/mis", "Comunicaciones asignadas a mí"],
  ["/ventanilla/seguimiento", "Seguimiento de términos y trámites abiertos"],
  ["/ventanilla/actos", "Decretos, resoluciones y otros actos administrativos"],
  ["/ventanilla/anuladas", "Radicados anulados (conservan su número)"],
  ["/ventanilla/informes", "Exportación y generación de informes"],
  ["/ventanilla/radicar", "Radicación oficial: entrada, salida o interna"],
  ["/editar", "Editar datos de la solicitud ciudadana"],
];

function LayoutInner() {
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const { headerActions } = usePqrsHeaderActions();
  const esCiudadano = primaryRole(user) === "ciudadano";
  const path = location.pathname;

  const tabs = esCiudadano ? TABS_OPERADOR.filter((t) => t.to === "/ventanilla") : TABS_OPERADOR;
  const showGmailConnect = canAccess(user, {
    roles: ["admin", "secretario"],
    permissions: [PERM.PQRS_CHANGE],
  });

  const match = SUBTITULOS.find(([k]) => path.includes(k));
  const esDetalle = /\/ventanilla\/\d+/.test(path);
  const subtitle = match
    ? match[1]
    : esDetalle
      ? "Detalle del radicado"
      : "Radicación oficial, PQRS, distribución, respuesta y envío — un solo flujo";
  const enBandeja = path === "/ventanilla" || path === "/ventanilla/";

  return (
    <div className="space-y-6">
      {!esCiudadano && (
        <Suspense fallback={null}>
          <ModuleAIAlertsBanner
            module="pqrs"
            onAlertClick={(a) =>
              a.object_id && navigate(`/ventanilla/${a.object_type === "pqrs" ? "pqrs/" : ""}${a.object_id}`)
            }
          />
        </Suspense>
      )}

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-[#3eafd4]/10 text-[#3eafd4]">
            <Mail className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-[#111827] sm:text-2xl">Ventanilla Única</h1>
            <p className="mt-0.5 text-xs text-slate-500 sm:text-sm">{subtitle}</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-2">
          {showGmailConnect ? <PqrsGmailConnectButton /> : null}
          {headerActions}
        </div>
      </div>

      {!esDetalle && (
        <nav className="flex flex-wrap gap-1 border-b border-slate-200">
          {tabs.map(({ to, end, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `inline-flex items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? "border-[#3eafd4] text-[#0e7490]"
                    : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-800"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>
      )}

      {enBandeja && !esCiudadano && (
        <Suspense fallback={null}>
          <PqrsAICommandBar
            onResultClick={(r) => navigate(`/ventanilla/pqrs/${r.object_id}`)}
          />
        </Suspense>
      )}

      <Outlet />
    </div>
  );
}

export default function CorrespondenciaLayout() {
  return (
    <PqrsHeaderActionsProvider>
      <LayoutInner />
    </PqrsHeaderActionsProvider>
  );
}
