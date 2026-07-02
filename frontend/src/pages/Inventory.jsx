import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n, loc } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { AlertTriangle, Plus, Minus, Package, Layers, Clock } from "lucide-react";
import { toast } from "sonner";

export default function Inventory() {
  const { t, lang } = useI18n();
  const [items, setItems] = useState([]);
  const [expiring, setExpiring] = useState([]);
  const [openBatch, setOpenBatch] = useState(null);
  const [batches, setBatches] = useState([]);
  const [bForm, setBForm] = useState({ batch_no: "", qty: 0, expiry: "", cost_per_unit: 0 });

  const load = async () => {
    const [{ data: inv }, { data: exp }] = await Promise.all([
      api.get("/inventory"), api.get("/inventory/expiring?days=7"),
    ]);
    setItems(inv); setExpiring(exp);
  };
  useEffect(() => { load(); }, []);

  const adjust = async (id, delta) => {
    await api.patch(`/inventory/${id}`, { delta });
    toast.success(delta > 0 ? "Added stock" : "Reduced stock");
    load();
  };

  const openBatches = async (item) => {
    setOpenBatch(item);
    const { data } = await api.get(`/inventory/${item.id}/batches`);
    setBatches(data);
  };

  const addBatch = async () => {
    if (bForm.qty <= 0) return toast.error("Qty required");
    try {
      await api.post(`/inventory/${openBatch.id}/batches`, bForm);
      toast.success("Batch added");
      setBForm({ batch_no: "", qty: 0, expiry: "", cost_per_unit: 0 });
      openBatches(openBatch); load();
    } catch { toast.error("Failed"); }
  };

  const low = items.filter((i) => i.stock <= i.reorder_level);
  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-6" data-testid="inventory-page">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Package className="h-6 w-6" /> {t("inventory")}</h1>
          <p className="text-muted-foreground text-sm">Live stock · batches · expiry</p>
        </div>
        <div className="flex gap-2">
          {low.length > 0 && (
            <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-primary/10 text-primary rounded-full text-sm font-medium">
              <AlertTriangle className="h-4 w-4" /> {low.length} {t("low_stock")}
            </div>
          )}
          {expiring.length > 0 && (
            <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-destructive/10 text-destructive rounded-full text-sm font-medium">
              <Clock className="h-4 w-4" /> {expiring.length} expiring
            </div>
          )}
        </div>
      </div>

      <div className="grid gap-3">
        {items.map((i) => {
          const isLow = i.stock <= i.reorder_level;
          const pct = Math.min(100, (i.stock / (i.reorder_level * 2)) * 100);
          return (
            <Card key={i.id} className={`p-4 ${isLow ? "border-primary/40 bg-primary/5" : ""}`} data-testid={`inv-${i.id}`}>
              <div className="flex items-center gap-4 flex-wrap">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <div className="font-semibold">{loc(i, "name", lang)}</div>
                    {isLow && <span className="text-[10px] uppercase font-bold text-primary bg-primary/10 px-2 py-0.5 rounded-full">{t("low_stock")}</span>}
                  </div>
                  <div className="text-xs text-muted-foreground mono">
                    {t("reorder")} @ {i.reorder_level} {i.unit} · ₹{i.cost_per_unit}/{i.unit}
                  </div>
                  <div className="mt-2 h-1.5 bg-muted rounded-full overflow-hidden">
                    <div className={`h-full ${isLow ? "bg-primary" : "bg-emerald-500"}`} style={{ width: `${pct}%` }} />
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-3xl mono font-bold">{i.stock}</div>
                  <div className="text-xs text-muted-foreground uppercase">{i.unit}</div>
                </div>
                <div className="flex gap-1 shrink-0">
                  <Button data-testid={`inv-dec-${i.id}`} size="icon" variant="outline" className="tactile" onClick={() => adjust(i.id, -1)}>
                    <Minus className="h-4 w-4" />
                  </Button>
                  <Button data-testid={`inv-inc-${i.id}`} size="icon" className="tactile" onClick={() => adjust(i.id, 1)}>
                    <Plus className="h-4 w-4" />
                  </Button>
                  <Button data-testid={`inv-batches-${i.id}`} size="icon" variant="secondary" className="tactile" onClick={() => openBatches(i)} title="Batches">
                    <Layers className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      <Dialog open={!!openBatch} onOpenChange={(o) => !o && setOpenBatch(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader><DialogTitle>{openBatch?.name} — Batches</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div className="max-h-56 overflow-y-auto space-y-1">
              {batches.length === 0 ? (
                <div className="text-sm text-muted-foreground text-center py-4">No batches yet</div>
              ) : batches.map((b) => {
                const near = b.expiry && b.expiry <= today;
                return (
                  <div key={b.id} className={`p-2 rounded flex items-center justify-between text-sm ${near ? "bg-destructive/10" : "bg-muted/40"}`} data-testid={`batch-${b.id}`}>
                    <div>
                      <div className="font-mono font-semibold">{b.batch_no}</div>
                      <div className="text-xs text-muted-foreground">expires {b.expiry || "—"}</div>
                    </div>
                    <div className="text-right mono">
                      <div>{b.qty} {b.unit}</div>
                      <div className="text-xs text-muted-foreground">₹{b.cost_per_unit}/{b.unit}</div>
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="border-t pt-3 space-y-2">
              <div className="text-xs uppercase text-muted-foreground">Add batch</div>
              <div className="grid grid-cols-2 gap-2">
                <Input placeholder="Batch no (auto)" value={bForm.batch_no} onChange={(e) => setBForm({ ...bForm, batch_no: e.target.value })} data-testid="batch-no" />
                <Input type="number" placeholder="Qty" value={bForm.qty} onChange={(e) => setBForm({ ...bForm, qty: parseFloat(e.target.value) || 0 })} data-testid="batch-qty" />
                <Input type="date" value={bForm.expiry} onChange={(e) => setBForm({ ...bForm, expiry: e.target.value })} data-testid="batch-expiry" />
                <Input type="number" placeholder="Cost/unit" value={bForm.cost_per_unit} onChange={(e) => setBForm({ ...bForm, cost_per_unit: parseFloat(e.target.value) || 0 })} />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button onClick={addBatch} data-testid="batch-add-btn"><Plus className="h-4 w-4" /> Add batch</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
