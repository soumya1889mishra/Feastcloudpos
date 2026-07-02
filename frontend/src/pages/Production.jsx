import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Flame, Trash2, TrendingDown, TrendingUp, Plus, Factory } from "lucide-react";
import { toast } from "sonner";

export default function Production() {
  const [tab, setTab] = useState("runs");
  const [runs, setRuns] = useState([]);
  const [wastage, setWastage] = useState([]);
  const [recipes, setRecipes] = useState([]);
  const [inv, setInv] = useState([]);
  const [variance, setVariance] = useState(null);
  const [showRun, setShowRun] = useState(false);
  const [showW, setShowW] = useState(false);
  const [runForm, setRunForm] = useState({ recipe_id: "", yield_qty: 1, actual_cost: 0 });
  const [wForm, setWForm] = useState({ item_name: "", qty: 0, reason: "spoilage" });

  const load = async () => {
    const [r, w, rec, i, v] = await Promise.all([
      api.get("/production"), api.get("/wastage"), api.get("/recipes"),
      api.get("/inventory"), api.get("/variance/summary"),
    ]);
    setRuns(r.data); setWastage(w.data); setRecipes(rec.data); setInv(i.data); setVariance(v.data);
  };
  useEffect(() => { load(); }, []);

  const logRun = async () => {
    if (!runForm.recipe_id) return toast.error("Pick a recipe");
    try {
      await api.post("/production", runForm);
      toast.success("Production run logged, inventory consumed");
      setShowRun(false); setRunForm({ recipe_id: "", yield_qty: 1, actual_cost: 0 });
      load();
    } catch { toast.error("Failed"); }
  };

  const logWastage = async () => {
    if (!wForm.item_name || wForm.qty <= 0) return toast.error("Item + qty required");
    try {
      await api.post("/wastage", wForm);
      toast.success("Wastage recorded");
      setShowW(false); setWForm({ item_name: "", qty: 0, reason: "spoilage" });
      load();
    } catch { toast.error("Failed"); }
  };

  const stat = (label, val, tone = "", icon = null) => (
    <Card className="p-4">
      <div className="text-xs uppercase text-muted-foreground">{label}</div>
      <div className={`text-2xl mono font-bold flex items-center gap-2 ${tone}`}>{icon}{val}</div>
    </Card>
  );

  return (
    <div className="space-y-6" data-testid="production-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Factory className="h-6 w-6" /> Production & Wastage</h1>
        <p className="text-muted-foreground text-sm">Recipe consumption tracking · variance vs theoretical · wastage log</p>
      </div>

      {variance && (
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          {stat("Runs", variance.runs)}
          {stat("Theoretical", `₹${variance.theoretical_cost}`)}
          {stat("Actual", `₹${variance.actual_cost}`)}
          {stat("Variance", `${variance.variance >= 0 ? "+" : ""}₹${variance.variance}`,
            variance.variance > 0 ? "text-destructive" : "text-emerald-600",
            variance.variance > 0 ? <TrendingUp className="h-5 w-5" /> : <TrendingDown className="h-5 w-5" />)}
          {stat("Wastage ₹", `₹${variance.wastage_cost}`, "text-destructive")}
        </div>
      )}

      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex gap-2">
          {[["runs", "Production Runs", runs.length], ["wastage", "Wastage Log", wastage.length]].map(([k, l, c]) => (
            <button key={k} onClick={() => setTab(k)} data-testid={`prod-tab-${k}`}
              className={`px-4 py-2 rounded-lg text-sm font-medium tactile ${tab === k ? "bg-primary text-primary-foreground" : "bg-card border border-border"}`}>
              {l} <span className="mono ml-1 opacity-80">{c}</span>
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          <Button data-testid="log-wastage-btn" variant="outline" onClick={() => setShowW(true)}>
            <Trash2 className="h-4 w-4" /> Log Wastage
          </Button>
          <Button data-testid="log-production-btn" onClick={() => setShowRun(true)}>
            <Flame className="h-4 w-4" /> Log Production
          </Button>
        </div>
      </div>

      {tab === "runs" && (
        <div className="space-y-2">
          {runs.length === 0 && <Card className="p-8 text-center text-muted-foreground">No production runs yet</Card>}
          {runs.map((r) => (
            <Card key={r.id} className="p-4" data-testid={`run-${r.id}`}>
              <div className="flex items-center justify-between flex-wrap gap-3">
                <div>
                  <div className="font-semibold">{r.recipe_name} <span className="text-xs mono text-muted-foreground">× {r.yield_qty}</span></div>
                  <div className="text-xs text-muted-foreground">
                    {r.consumed.map((c) => `${c.name} ${c.qty}${c.unit}`).join(" · ")}
                  </div>
                </div>
                <div className="flex gap-6 text-right text-sm">
                  <div><div className="text-[10px] uppercase text-muted-foreground">Theoretical</div><div className="mono">₹{r.theoretical_cost}</div></div>
                  <div><div className="text-[10px] uppercase text-muted-foreground">Actual</div><div className="mono">₹{r.actual_cost}</div></div>
                  <div><div className="text-[10px] uppercase text-muted-foreground">Variance</div><div className={`mono font-bold ${r.variance > 0 ? "text-destructive" : "text-emerald-600"}`}>{r.variance >= 0 ? "+" : ""}₹{r.variance}</div></div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === "wastage" && (
        <div className="space-y-2">
          {wastage.length === 0 && <Card className="p-8 text-center text-muted-foreground">No wastage recorded</Card>}
          {wastage.map((w) => (
            <Card key={w.id} className="p-4 flex items-center justify-between" data-testid={`wastage-${w.id}`}>
              <div>
                <div className="font-semibold">{w.item_name} <span className="mono text-sm text-muted-foreground">{w.qty} {w.unit}</span></div>
                <div className="text-xs text-muted-foreground">{w.reason} · logged by {w.logged_by}</div>
              </div>
              <div className="text-right">
                <div className="text-lg mono font-bold text-destructive">-₹{w.cost}</div>
                <div className="text-[10px] text-muted-foreground mono">{new Date(w.created_at).toLocaleString()}</div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={showRun} onOpenChange={setShowRun}>
        <DialogContent>
          <DialogHeader><DialogTitle>Log production run</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div>
              <div className="text-xs mb-1">Recipe</div>
              <select value={runForm.recipe_id} onChange={(e) => setRunForm({ ...runForm, recipe_id: e.target.value })}
                className="w-full h-9 px-2 rounded border border-input bg-background text-sm" data-testid="run-recipe">
                <option value="">Select recipe…</option>
                {recipes.map((r) => <option key={r.id} value={r.id}>{r.name} ({r.yield_qty})</option>)}
              </select>
            </div>
            <div>
              <div className="text-xs mb-1">Yield multiplier (batches)</div>
              <Input type="number" value={runForm.yield_qty} onChange={(e) => setRunForm({ ...runForm, yield_qty: parseFloat(e.target.value) || 1 })} data-testid="run-yield" />
            </div>
            <div>
              <div className="text-xs mb-1">Actual cost (₹, optional)</div>
              <Input type="number" value={runForm.actual_cost} onChange={(e) => setRunForm({ ...runForm, actual_cost: parseFloat(e.target.value) || 0 })} data-testid="run-actual-cost" />
              <div className="text-[10px] text-muted-foreground mt-1">Leave 0 to use theoretical cost</div>
            </div>
          </div>
          <DialogFooter><Button onClick={logRun} data-testid="run-save"><Flame className="h-4 w-4" /> Log & consume inventory</Button></DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={showW} onOpenChange={setShowW}>
        <DialogContent>
          <DialogHeader><DialogTitle>Log wastage</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div>
              <div className="text-xs mb-1">Item</div>
              <select value={wForm.item_name} onChange={(e) => setWForm({ ...wForm, item_name: e.target.value })}
                className="w-full h-9 px-2 rounded border border-input bg-background text-sm" data-testid="wastage-item">
                <option value="">Select item…</option>
                {inv.map((i) => <option key={i.id} value={i.name}>{i.name} ({i.stock} {i.unit})</option>)}
              </select>
            </div>
            <div>
              <div className="text-xs mb-1">Qty</div>
              <Input type="number" value={wForm.qty} onChange={(e) => setWForm({ ...wForm, qty: parseFloat(e.target.value) || 0 })} data-testid="wastage-qty" />
            </div>
            <div>
              <div className="text-xs mb-1">Reason</div>
              <select value={wForm.reason} onChange={(e) => setWForm({ ...wForm, reason: e.target.value })}
                className="w-full h-9 px-2 rounded border border-input bg-background text-sm" data-testid="wastage-reason">
                {["spoilage", "burnt", "dropped", "over_prep", "customer_return", "quality_reject"].map((r) => <option key={r}>{r}</option>)}
              </select>
            </div>
          </div>
          <DialogFooter><Button onClick={logWastage} data-testid="wastage-save"><Trash2 className="h-4 w-4" /> Record wastage</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
