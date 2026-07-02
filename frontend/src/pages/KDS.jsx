import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Clock, Flame, CheckCheck } from "lucide-react";

function elapsed(iso) {
  const s = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  const m = Math.floor(s / 60);
  return `${m}:${(s % 60).toString().padStart(2, "0")}`;
}

export default function KDS() {
  const { t } = useI18n();
  const [orders, setOrders] = useState([]);
  const [station, setStation] = useState("all");
  const [, setTick] = useState(0);

  const load = async () => { const { data } = await api.get("/kds"); setOrders(data); };
  useEffect(() => {
    load();
    const poll = setInterval(load, 5000);
    const ticker = setInterval(() => setTick((n) => n + 1), 1000);
    return () => { clearInterval(poll); clearInterval(ticker); };
  }, []);

  const advance = async (id, next) => {
    await api.patch(`/orders/${id}/status`, { status: next });
    load();
  };

  const stations = Array.from(new Set(orders.flatMap((o) => o.items.map((i) => i.station || "main"))));
  const filtered = station === "all" ? orders : orders.filter((o) => o.items.some((i) => (i.station || "main") === station));

  return (
    <div className="dark min-h-screen bg-background text-foreground -mx-4 -my-6 px-4 py-6" data-testid="kds-page">
      <div className="max-w-7xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Flame className="h-6 w-6 text-primary" /> {t("kds")}</h1>
            <div className="text-xs text-muted-foreground uppercase tracking-widest">Live · auto refresh 5s</div>
          </div>
          <div className="text-sm mono text-muted-foreground">{filtered.length} active</div>
        </div>

        <div className="flex gap-2 mb-4 overflow-x-auto no-scrollbar">
          {["all", ...stations].map((s) => (
            <button
              key={s}
              data-testid={`kds-station-${s}`}
              onClick={() => setStation(s)}
              className={`px-3 py-1.5 rounded-full text-xs font-mono uppercase whitespace-nowrap tactile border ${
                station === s ? "bg-primary text-primary-foreground border-primary" : "bg-card border-border text-muted-foreground"
              }`}
            >{s} · {s === "all" ? orders.length : orders.filter((o) => o.items.some((i) => (i.station || "main") === s)).length}</button>
          ))}
        </div>

        {filtered.length === 0 ? (
          <div className="text-center py-16 text-muted-foreground">No active tickets</div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {filtered.map((o) => {
              const secs = Math.floor((Date.now() - new Date(o.created_at).getTime()) / 1000);
              const overdue = secs > 600; // 10 min
              return (
                <div
                  key={o.id}
                  data-testid={`kds-ticket-${o.ticket_no}`}
                  className={`rounded-xl border p-4 bg-card ${overdue ? "border-destructive/60 shadow-[inset_0_0_0_1px_rgba(216,67,57,0.3)]" : "border-border"}`}
                >
                  <div className="flex items-center justify-between mb-3">
                    <div>
                      <div className="text-xs text-muted-foreground uppercase tracking-wider">{t("ticket")}</div>
                      <div className="text-2xl mono font-bold">#{o.ticket_no}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-xs text-muted-foreground uppercase">{t("table")}</div>
                      <div className="text-lg mono font-semibold">{o.table}</div>
                      {o.source && <div className="text-[10px] mono uppercase text-primary">{o.source}</div>}
                    </div>
                  </div>
                  <div className={`flex items-center gap-1 text-sm mono mb-3 ${overdue ? "text-destructive" : "text-accent"}`}>
                    <Clock className="h-3.5 w-3.5" /> {elapsed(o.created_at)}
                  </div>
                  <div className="space-y-1.5 mb-4">
                    {o.items.map((it, idx) => (
                      <div key={idx} className="flex items-start gap-2 text-sm">
                        <span className="mono font-bold text-primary w-6">×{it.qty}</span>
                        <span className="flex-1">{it.name}</span>
                        <span className="text-[10px] mono uppercase text-muted-foreground">{it.station}</span>
                      </div>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    {o.status === "new" && (
                      <Button data-testid={`kds-start-${o.ticket_no}`} className="flex-1 tactile" onClick={() => advance(o.id, "preparing")}>
                        Start
                      </Button>
                    )}
                    {o.status === "preparing" && (
                      <Button data-testid={`kds-ready-${o.ticket_no}`} className="flex-1 tactile bg-emerald-600 hover:bg-emerald-700" onClick={() => advance(o.id, "ready")}>
                        <CheckCheck className="h-4 w-4" /> {t("ready")}
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
