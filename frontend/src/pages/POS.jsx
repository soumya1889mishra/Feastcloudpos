import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n, loc } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Plus, Minus, Trash2, Loader2, CreditCard, Wallet, Smartphone, CheckCircle2, Printer } from "lucide-react";
import { toast } from "sonner";

export default function POS() {
  const { t, lang } = useI18n();
  const [menu, setMenu] = useState([]);
  const [cart, setCart] = useState([]);
  const [table, setTable] = useState("T-1");
  const [cat, setCat] = useState("all");
  const [loading, setLoading] = useState(false);
  const [payOrder, setPayOrder] = useState(null);
  const [orderType, setOrderType] = useState("dine_in"); // dine_in | takeaway | delivery
  const [pay, setPay] = useState({ discount_pct: 0, gst_rate: 5, method: "cash", customer_name: "", customer_phone: "" });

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
      const { data } = await api.post("/orders", { table: orderType === "dine_in" ? table : `${orderType.toUpperCase()}-${table}`, items: cart });
      toast.success(`${t("ticket")} #${data.ticket_no} → ${t("kds")}`);
      setCart([]);
      setPayOrder(data); // open pay dialog
    } catch { toast.error("Failed"); } finally { setLoading(false); }
  };

  const printKot = (orderId) => {
    const token = localStorage.getItem("ros_token");
    window.open(`${process.env.REACT_APP_BACKEND_URL}/api/orders/${orderId}/kot?auth=${token}`, "_blank", "width=420,height=700");
  };

  const subtotal = payOrder?.total || 0;
  const discount = subtotal * pay.discount_pct / 100;
  const afterDisc = subtotal - discount;
  const gst = afterDisc * pay.gst_rate / 100;
  const grandTotal = Math.round((afterDisc + gst) * 100) / 100;

  const settlePayment = async () => {
    try {
      await api.post(`/orders/${payOrder.id}/pay`, {
        discount_pct: pay.discount_pct,
        gst_rate: pay.gst_rate,
        payments: [{ method: pay.method, amount: grandTotal }],
        customer_name: pay.customer_name,
        customer_phone: pay.customer_phone,
      });
      toast.success(`Paid ₹${grandTotal.toFixed(2)} via ${pay.method.toUpperCase()}`);
      setPayOrder(null);
      setPay({ discount_pct: 0, gst_rate: 5, method: "cash", customer_name: "", customer_phone: "" });
    } catch (e) { toast.error(e?.response?.data?.detail || "Payment failed"); }
  };

  return (
    <div className="grid lg:grid-cols-5 gap-6" data-testid="pos-page">
      <div className="lg:col-span-3 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <h1 className="text-3xl font-bold tracking-tight">{t("pos")}</h1>
          <div className="flex items-center gap-3 flex-wrap">
            <div className="flex bg-muted rounded-lg p-0.5" data-testid="pos-order-type">
              {[
                { k: "dine_in", label: "Dine-in" },
                { k: "takeaway", label: "Takeaway" },
                { k: "delivery", label: "Delivery" },
              ].map((m) => (
                <button
                  key={m.k}
                  data-testid={`order-type-${m.k}`}
                  onClick={() => setOrderType(m.k)}
                  className={`px-3 py-1.5 text-xs font-semibold rounded-md tactile ${orderType === m.k ? "bg-primary text-primary-foreground" : "text-muted-foreground"}`}
                >{m.label}</button>
              ))}
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs uppercase text-muted-foreground">{orderType === "dine_in" ? t("table") : orderType === "takeaway" ? "Ref" : "Rider"}</span>
              <Input
                data-testid="pos-table"
                value={table}
                onChange={(e) => setTable(e.target.value)}
                className="w-24 mono font-semibold text-center"
              />
            </div>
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

      <Dialog open={!!payOrder} onOpenChange={(o) => !o && setPayOrder(null)}>
        <DialogContent className="max-w-md" data-testid="pay-dialog">
          <DialogHeader>
            <DialogTitle>Settle payment · #{payOrder?.ticket_no}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="bg-muted/40 rounded-lg p-4 space-y-1">
              <div className="flex justify-between text-sm"><span>Subtotal</span><span className="mono">₹{subtotal.toFixed(2)}</span></div>
              <div className="flex justify-between text-sm items-center">
                <span>Discount</span>
                <div className="flex items-center gap-2">
                  <Input type="number" value={pay.discount_pct} onChange={(e) => setPay({ ...pay, discount_pct: parseFloat(e.target.value) || 0 })} className="w-16 h-8 mono text-right" data-testid="pay-discount" />
                  <span className="text-xs">%</span>
                  <span className="mono w-16 text-right text-destructive">-₹{discount.toFixed(2)}</span>
                </div>
              </div>
              <div className="flex justify-between text-sm items-center">
                <span>GST</span>
                <div className="flex items-center gap-2">
                  <select value={pay.gst_rate} onChange={(e) => setPay({ ...pay, gst_rate: parseFloat(e.target.value) })} className="h-8 px-2 rounded border border-input bg-background text-sm mono" data-testid="pay-gst">
                    <option value="0">0%</option><option value="5">5%</option><option value="12">12%</option><option value="18">18%</option>
                  </select>
                  <span className="mono w-16 text-right">+₹{gst.toFixed(2)}</span>
                </div>
              </div>
              <div className="border-t pt-2 flex justify-between font-bold">
                <span>Grand Total</span><span className="mono text-lg" data-testid="pay-grand-total">₹{grandTotal.toFixed(2)}</span>
              </div>
            </div>

            <div>
              <div className="text-xs uppercase text-muted-foreground mb-2">Customer (optional)</div>
              <div className="grid grid-cols-2 gap-2">
                <Input placeholder="Name" value={pay.customer_name} onChange={(e) => setPay({ ...pay, customer_name: e.target.value })} data-testid="pay-cust-name" />
                <Input placeholder="Phone" value={pay.customer_phone} onChange={(e) => setPay({ ...pay, customer_phone: e.target.value })} data-testid="pay-cust-phone" />
              </div>
              <div className="text-[10px] text-muted-foreground mt-1">Loyalty points auto-credit if phone matches existing customer</div>
            </div>

            <div>
              <div className="text-xs uppercase text-muted-foreground mb-2">Payment method</div>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { m: "cash", label: "Cash", icon: Wallet },
                  { m: "upi", label: "UPI", icon: Smartphone },
                  { m: "card", label: "Card", icon: CreditCard },
                ].map(({ m, label, icon: Icon }) => (
                  <button key={m} onClick={() => setPay({ ...pay, method: m })} data-testid={`pay-method-${m}`}
                    className={`flex flex-col items-center gap-1 p-3 rounded-lg border tactile ${pay.method === m ? "border-primary bg-primary/5" : "border-border"}`}>
                    <Icon className="h-5 w-5" /><span className="text-xs font-medium">{label}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => printKot(payOrder.id)} data-testid="pay-kot-btn"><Printer className="h-4 w-4" /> Print KOT</Button>
            <Button data-testid="pay-settle-btn" onClick={settlePayment} className="tactile"><CheckCircle2 className="h-4 w-4" /> Collect ₹{grandTotal.toFixed(2)}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
