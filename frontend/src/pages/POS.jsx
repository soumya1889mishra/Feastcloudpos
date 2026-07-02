import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n, loc } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Plus, Minus, Trash2, Leaf, Loader2 } from "lucide-react";
import { toast } from "sonner";

export default function POS() {
  const { t, lang } = useI18n();
  const [menu, setMenu] = useState([]);
  const [cart, setCart] = useState([]);
  const [table, setTable] = useState("T-1");
  const [cat, setCat] = useState("all");
  const [loading, setLoading] = useState(false);

  useEffect(() => { api.get("/menu").then((r) => setMenu(r.data)); }, []);

  const cats = ["all", ...Array.from(new Set(menu.map((m) => m.category)))];
  const filtered = cat === "all" ? menu : menu.filter((m) => m.category === cat);

  const add = (item) => {
    setCart((c) => {
      const found = c.find((i) => i.item_id === item.id);
      if (found) return c.map((i) => (i.item_id === item.id ? { ...i, qty: i.qty + 1 } : i));
      return [...c, { item_id: item.id, name: item.name, price: item.price, qty: 1, station: item.station }];
    });
  };
  const inc = (id) => setCart((c) => c.map((i) => (i.item_id === id ? { ...i, qty: i.qty + 1 } : i)));
  const dec = (id) => setCart((c) => c.flatMap((i) => (i.item_id === id ? (i.qty > 1 ? [{ ...i, qty: i.qty - 1 }] : []) : [i])));
  const remove = (id) => setCart((c) => c.filter((i) => i.item_id !== id));

  const total = cart.reduce((s, i) => s + i.qty * i.price, 0);

  const place = async () => {
    if (cart.length === 0) return;
    setLoading(true);
    try {
      const { data } = await api.post("/orders", { table, items: cart });
      toast.success(`${t("ticket")} #${data.ticket_no} → ${t("kds")}`);
      setCart([]);
    } catch { toast.error("Failed"); } finally { setLoading(false); }
  };

  return (
    <div className="grid lg:grid-cols-5 gap-6" data-testid="pos-page">
      <div className="lg:col-span-3 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <h1 className="text-3xl font-bold tracking-tight">{t("pos")}</h1>
          <div className="flex items-center gap-2">
            <span className="text-xs uppercase text-muted-foreground">{t("table")}</span>
            <Input
              data-testid="pos-table"
              value={table}
              onChange={(e) => setTable(e.target.value)}
              className="w-24 mono font-semibold text-center"
            />
          </div>
        </div>

        <div className="flex gap-2 overflow-x-auto no-scrollbar pb-1">
          {cats.map((c) => (
            <button
              key={c}
              data-testid={`pos-cat-${c}`}
              onClick={() => setCat(c)}
              className={`px-4 py-1.5 rounded-full text-sm font-medium whitespace-nowrap tactile border ${
                cat === c ? "bg-primary text-primary-foreground border-primary" : "bg-card border-border text-foreground"
              }`}
            >{c}</button>
          ))}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {filtered.map((item) => (
            <button
              key={item.id}
              data-testid={`pos-item-${item.id}`}
              onClick={() => add(item)}
              className="text-left p-4 rounded-xl bg-card border border-border shadow-sm hover:border-primary hover:shadow-md transition-all tactile"
            >
              <div className="flex items-start justify-between mb-2">
                <div className={`h-4 w-4 rounded-sm border ${item.veg ? "border-emerald-600" : "border-red-600"} flex items-center justify-center`}>
                  <div className={`h-2 w-2 rounded-full ${item.veg ? "bg-emerald-600" : "bg-red-600"}`} />
                </div>
                <span className="text-[10px] font-mono uppercase text-muted-foreground">{item.station}</span>
              </div>
              <div className="text-sm font-semibold leading-tight mb-1 line-clamp-2 min-h-[2.5rem]">{loc(item, "name", lang)}</div>
              <div className="text-lg mono font-bold text-primary">₹{item.price}</div>
            </button>
          ))}
        </div>
      </div>

      <div className="lg:col-span-2">
        <Card className="p-4 sticky top-24">
          <div className="flex items-center justify-between mb-4">
            <div className="font-semibold text-lg">Order · {table}</div>
            <Badge variant="secondary" className="mono">{cart.reduce((s, i) => s + i.qty, 0)} items</Badge>
          </div>
          {cart.length === 0 ? (
            <div className="text-center text-muted-foreground py-8 text-sm">Tap an item to add</div>
          ) : (
            <div className="space-y-2 max-h-[50vh] overflow-y-auto mb-4">
              {cart.map((i) => (
                <div key={i.item_id} className="flex items-center gap-2 p-2 rounded-lg bg-muted/50" data-testid={`cart-line-${i.item_id}`}>
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-medium truncate">{i.name}</div>
                    <div className="text-xs text-muted-foreground mono">₹{i.price} × {i.qty}</div>
                  </div>
                  <button data-testid={`cart-dec-${i.item_id}`} onClick={() => dec(i.item_id)} className="h-7 w-7 rounded bg-card border grid place-items-center tactile"><Minus className="h-3 w-3" /></button>
                  <span className="w-6 text-center mono text-sm font-semibold">{i.qty}</span>
                  <button data-testid={`cart-inc-${i.item_id}`} onClick={() => inc(i.item_id)} className="h-7 w-7 rounded bg-card border grid place-items-center tactile"><Plus className="h-3 w-3" /></button>
                  <button onClick={() => remove(i.item_id)} className="h-7 w-7 rounded text-destructive grid place-items-center"><Trash2 className="h-3 w-3" /></button>
                </div>
              ))}
            </div>
          )}
          <div className="flex items-center justify-between border-t border-border pt-3 mb-3">
            <div className="text-sm text-muted-foreground uppercase tracking-wider">{t("total")}</div>
            <div className="text-2xl mono font-bold" data-testid="pos-total">₹{total.toFixed(2)}</div>
          </div>
          <Button
            data-testid="pos-place-order"
            disabled={cart.length === 0 || loading}
            onClick={place}
            className="w-full h-12 text-base tactile"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : t("place_order")}
          </Button>
        </Card>
      </div>
    </div>
  );
}
