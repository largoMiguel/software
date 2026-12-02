/** Piezas de UI compartidas de la Ventanilla Única (un solo estilo para todo el módulo). */
export const input = "w-full rounded-[0.3rem] border border-slate-300 px-3 py-2 text-sm";
export const btn =
  "rounded-[0.3rem] bg-[#3eafd4] px-4 py-2 text-sm font-medium text-white disabled:opacity-60";
export const btnGhost =
  "rounded-[0.3rem] border border-slate-200 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50";
export const fmt = (d: string | null | undefined) => (d ? new Date(d).toLocaleString("es-CO") : "—");

export function Card({
  title,
  children,
  tone,
}: {
  title: string;
  children: React.ReactNode;
  tone?: string;
}) {
  return (
    <section className={`rounded-xl border bg-white p-5 shadow-sm ${tone ?? "border-slate-200"}`}>
      <h3 className="mb-3 font-semibold text-[#111827]">{title}</h3>
      {children}
    </section>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-xs uppercase text-slate-400">{label}</div>
      <div className="text-slate-800">{children || "—"}</div>
    </div>
  );
}

export function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4 pt-16">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h2 className="font-semibold text-[#111827]">{title}</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700">
            ✕
          </button>
        </div>
        <div className="space-y-3 p-5">{children}</div>
      </div>
    </div>
  );
}
