import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n, loc } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { AlertTriangle, Plus, Minus, Package } from "lucide-react";
import { toast } from "sonner";

export default function Inventory() {
  const { t, lang } = useI18n();
  const [items, setItems] = useState([]);

  const load = async () => { const { data } = await api.get("/inventory"); setItems(data); };
  useEffect(() => { load(); }, []);

  const adjust = async (id, delta) => {
    await api.patch(`/inventory/${id}`, { delta });
    toast.success(delta > 0 ? "Added stock" : "Reduced stock");
    load();
  };

  const low = items.filter((i) => i.stock <= i.reorder_level);

  return (
    <div className="space-y-6" data-testid="inventory-page">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Package className="h-6 w-6" /> {t("inventory")}</h1>
          <p className="text-muted-foreground text-sm">Live stock levels across all stations</p>
        </div>
        {low.length > 0 && (
          <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-primary/10 text-primary rounded-full text-sm font-medium">
            <AlertTriangle className="h-4 w-4" /> {low.length} {t("low_stock")}
          </div>
        )}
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
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
