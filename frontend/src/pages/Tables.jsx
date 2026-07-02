import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { LayoutGrid, Plus, Users2, CheckCircle2, Clock } from "lucide-react";
import { toast } from "sonner";

const STATE_COLORS = {
  free: "border-emerald-500/40 bg-emerald-500/5 hover:bg-emerald-500/10",
  seated: "border-primary/40 bg-primary/5",
  ready: "border-accent/60 bg-accent/10",
};

export default function Tables() {
  const [tables, setTables] = useState([]);
  const [label, setLabel] = useState("");
  const [seats, setSeats] = useState(4);

  const load = async () => { const { data } = await api.get("/tables"); setTables(data); };
  useEffect(() => { load(); const p = setInterval(load, 8000); return () => clearInterval(p); }, []);

  const addTable = async () => {
    if (!label) return toast.error("Label required");
    await api.post("/tables", { label, seats });
    toast.success("Table added");
    setLabel(""); setSeats(4); load();
  };

  const stateOf = (t) => t.open_order ? (t.open_order.status === "ready" ? "ready" : "seated") : "free";
  const timeSince = (iso) => {
    const s = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
    return s < 60 ? `${s}m` : `${Math.floor(s / 60)}h${s % 60}m`;
  };

  return (
    <div className="space-y-6" data-testid="tables-page">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><LayoutGrid className="h-6 w-6" /> Tables</h1>
          <p className="text-muted-foreground text-sm">Dine-in floor plan · live status</p>
        </div>
        <div className="flex items-end gap-2">
          <div>
            <label className="text-[10px] uppercase text-muted-foreground">Label</label>
            <Input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="T-9" className="w-24" data-testid="table-label" />
          </div>
          <div>
            <label className="text-[10px] uppercase text-muted-foreground">Seats</label>
            <Input type="number" value={seats} onChange={(e) => setSeats(parseInt(e.target.value) || 4)} className="w-20 mono" data-testid="table-seats" />
          </div>
          <Button onClick={addTable} data-testid="add-table-btn"><Plus className="h-4 w-4" /> Add</Button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
        {tables.map((t) => {
          const s = stateOf(t);
          return (
            <Card key={t.id} className={`p-4 border-2 ${STATE_COLORS[s]} transition-colors`} data-testid={`table-${t.label}`}>
              <div className="flex items-start justify-between mb-2">
                <div className="mono text-2xl font-bold">{t.label}</div>
                <div className="flex items-center gap-1 text-xs text-muted-foreground"><Users2 className="h-3 w-3" /> {t.seats}</div>
              </div>
              {t.open_order ? (
                <div>
                  <div className="flex items-center gap-1 text-[10px] uppercase font-mono mb-1">
                    {t.open_order.status === "ready" ? <CheckCircle2 className="h-3 w-3 text-emerald-600" /> : <Clock className="h-3 w-3" />}
                    {t.open_order.status}
                  </div>
                  <div className="text-xs">#{t.open_order.ticket_no} · <span className="font-mono">₹{t.open_order.total}</span></div>
                  <div className="text-[10px] text-muted-foreground mono">{timeSince(t.open_order.created_at)}</div>
                </div>
              ) : (
                <div className="text-xs text-emerald-700 font-medium">Free</div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
