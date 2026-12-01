import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BarChart3,
  Ban,
  ClipboardList,
  FileSignature,
  Inbox,
  LayoutDashboard,
  Mail,
  MailPlus,
  Radar,
  Send,
  UserCheck,
  Building2,
} from "lucide-react";

const tabs = [
  { to: "/correspondencia", end: true, label: "Resumen", icon: LayoutDashboard },
  { to: "/correspondencia/ventanilla", end: false, label: "Ventanilla Única", icon: MailPlus },
  { to: "/correspondencia/entrada", end: false, label: "Recibidas", icon: Inbox },
  { to: "/correspondencia/salida", end: false, label: "Enviadas", icon: Send },
  { to: "/correspondencia/internas", end: false, label: "Internas", icon: Building2 },
  { to: "/correspondencia/pendientes", end: false, label: "Por clasificar / distribuir", icon: ClipboardList },
  { to: "/correspondencia/mis", end: false, label: "Mis comunicaciones", icon: UserCheck },
  { to: "/correspondencia/seguimiento", end: false, label: "Seguimiento", icon: Radar },
  { to: "/correspondencia/actos", end: false, label: "Actos administrativos", icon: FileSignature },
  { to: "/correspondencia/anuladas", end: false, label: "Anuladas", icon: Ban },
  { to: "/correspondencia/informes", end: false, label: "Informes", icon: BarChart3 },
];

const SUBTITULOS: [string, string][] = [
  ["/ventanilla", "Ventanilla Única — recepción y radicación centralizada"],
  ["/entrada", "Comunicaciones oficiales recibidas"],
  ["/salida", "Comunicaciones oficiales enviadas"],
  ["/internas", "Comunicaciones oficiales internas"],
  ["/pendientes", "Pendientes de clasificación y distribución"],
  ["/mis", "Comunicaciones asignadas a mí"],
  ["/seguimiento", "Seguimiento de términos y trámites abiertos"],
  ["/actos", "Decretos, resoluciones y otros actos administrativos"],
  ["/anuladas", "Radicados anulados (conservan su número)"],
  ["/informes", "Exportación Excel y PDF"],
];

export default function CorrespondenciaLayout() {
  const location = useLocation();
  const match = SUBTITULOS.find(([k]) => location.pathname.includes(k));
  const subtitle = match
    ? match[1]
    : location.pathname.match(/\/correspondencia\/\d+/)
      ? "Detalle del radicado"
      : "Servicio central de radicación oficial";

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-[#3eafd4]/10 text-[#3eafd4]">
          <Mail className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-[#111827] sm:text-2xl">Correspondencia</h1>
          <p className="mt-0.5 text-xs text-slate-500 sm:text-sm">{subtitle}</p>
        </div>
      </div>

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

      <Outlet />
    </div>
  );
}
