import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { ShoppingCart, Truck, Package, CheckCircle2, Star, Plus, Trash2, MessageCircle } from "lucide-react";
import { toast } from "sonner";

export default function Procurement() {
  const [tab, setTab] = useState("pos");
  const [vendors, setVendors] = useState([]);
  const [pos, setPos] = useState([]);
  const [grns, setGrns] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [showNew, setShowNew] = useState(false);
  const [selVendor, setSelVendor] = useState(null);
  const [items, setItems] = useState([{ name: "", qty: 0, unit: "kg", rate: 0 }]);

  const load = async () => {
    const [v, p, g, inv] = await Promise.all([
      api.get("/vendors"), api.get("/purchase-orders"), api.get("/grns"), api.get("/inventory"),
    ]);
    setVendors(v.data); setPos(p.data); setGrns(g.data); setInventory(inv.data);
  };
  useEffect(() => { load(); }, []);

  const createPO = async () => {
    if (!selVendor) return toast.error("Select vendor");
    const validItems = items.filter((i) => i.name && i.qty > 0 && i.rate > 0);
    if (!validItems.length) return toast.error("Add items");
    try {
      await api.post("/purchase-orders", {
        vendor_id: selVendor.id, vendor_name: selVendor.name, items: validItems,
      });
      toast.success("PO created & sent to vendor");
      setShowNew(false); setSelVendor(null); setItems([{ name: "", qty: 0, unit: "kg", rate: 0 }]);
      load();
    } catch { toast.error("Failed"); }
  };

  const receivePO = async (po) => {
    try {
      await api.post(`/purchase-orders/${po.id}/receive`, { items: po.items });
      toast.success(`GRN created · Inventory updated`);
      load();
    } catch { toast.error("Failed"); }
  };

  const shareWhatsApp = async (po) => {
    try {
      const { data } = await api.get(`/purchase-orders/${po.id}/whatsapp-link`);
      window.open(data.wa_link, "_blank");
      toast.success(`Opening WhatsApp for ${data.vendor_name}`);
    } catch { toast.error("Failed"); }
  };

  const total = items.reduce((s, i) => s + (i.qty || 0) * (i.rate || 0), 0);

  return (
    <div className="space-y-6" data-testid="procurement-page">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Truck className="h-6 w-6" /> Procurement</h1>
          <p className="text-muted-foreground text-sm">Vendors · Purchase Orders · Goods Receipt</p>
        </div>
        <Dialog open={showNew} onOpenChange={setShowNew}>
          <DialogTrigger asChild>
            <Button data-testid="new-po-btn"><Plus className="h-4 w-4" /> New PO</Button>
          </DialogTrigger>
          <DialogContent className="max-w-2xl">
            <DialogHeader><DialogTitle>New Purchase Order</DialogTitle></DialogHeader>
            <div className="space-y-4">
              <div>
                <div className="text-xs uppercase text-muted-foreground mb-2">Vendor</div>
                <div className="grid grid-cols-2 gap-2">
                  {vendors.map((v) => (
                    <button key={v.id} onClick={() => setSelVendor(v)} data-testid={`po-vendor-${v.id}`}
                      className={`text-left p-2 rounded border tactile ${selVendor?.id === v.id ? "border-primary bg-primary/5" : "border-border"}`}>
                      <div className="text-sm font-semibold">{v.name}</div>
                      <div className="text-xs text-muted-foreground">{v.categories.join(", ")}</div>
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <div className="text-xs uppercase text-muted-foreground mb-2">Items</div>
                <div className="space-y-2">
                  {items.map((it, idx) => (
                    <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                      <select value={it.name} onChange={(e) => { const c = [...items]; c[idx].name = e.target.value; setItems(c); }}
                        className="col-span-5 h-9 px-2 rounded border border-input bg-background text-sm" data-testid={`po-item-name-${idx}`}>
                        <option value="">Select item…</option>
                        {inventory.map((i) => <option key={i.id} value={i.name}>{i.name}</option>)}
                      </select>
                      <Input type="number" placeholder="Qty" value={it.qty} onChange={(e) => { const c = [...items]; c[idx].qty = parseFloat(e.target.value) || 0; setItems(c); }} className="col-span-2 mono" data-testid={`po-item-qty-${idx}`} />
                      <Input placeholder="Unit" value={it.unit} onChange={(e) => { const c = [...items]; c[idx].unit = e.target.value; setItems(c); }} className="col-span-2" />
                      <Input type="number" placeholder="Rate ₹" value={it.rate} onChange={(e) => { const c = [...items]; c[idx].rate = parseFloat(e.target.value) || 0; setItems(c); }} className="col-span-2 mono" data-testid={`po-item-rate-${idx}`} />
                      <button onClick={() => setItems(items.filter((_, i) => i !== idx))} className="col-span-1 text-destructive"><Trash2 className="h-4 w-4" /></button>
                    </div>
                  ))}
                  <Button variant="outline" size="sm" onClick={() => setItems([...items, { name: "", qty: 0, unit: "kg", rate: 0 }])}>
                    <Plus className="h-3 w-3" /> Add line
                  </Button>
                </div>
              </div>
              <div className="flex items-center justify-between border-t pt-3">
                <div className="text-sm">Total</div>
                <div className="text-xl font-bold mono">₹{total.toFixed(2)}</div>
              </div>
            </div>
            <DialogFooter>
              <Button data-testid="po-submit" onClick={createPO}>Send PO</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      <div className="flex gap-2">
        {[["pos", "Purchase Orders", pos.length], ["vendors", "Vendors", vendors.length], ["grns", "GRN History", grns.length]].map(([k, l, c]) => (
          <button key={k} onClick={() => setTab(k)} data-testid={`proc-tab-${k}`}
            className={`px-4 py-2 rounded-lg text-sm font-medium tactile ${tab === k ? "bg-primary text-primary-foreground" : "bg-card border border-border"}`}>
            {l} <span className="mono ml-1 opacity-80">{c}</span>
          </button>
        ))}
      </div>

      {tab === "vendors" && (
        <div className="grid md:grid-cols-2 gap-3">
          {vendors.map((v) => (
            <Card key={v.id} className="p-4" data-testid={`vendor-${v.id}`}>
              <div className="flex items-start justify-between mb-2">
                <div className="font-semibold">{v.name}</div>
                <div className="flex items-center gap-1 text-sm"><Star className="h-3.5 w-3.5 fill-accent text-accent" /> <span className="mono">{v.rating}</span></div>
              </div>
              <div className="text-xs text-muted-foreground mb-2">{v.contact} · {v.phone}</div>
              <div className="flex flex-wrap gap-1">{v.categories.map((c) => <Badge key={c} variant="secondary" className="text-[10px]">{c}</Badge>)}</div>
            </Card>
          ))}
        </div>
      )}

      {tab === "pos" && (
        <div className="space-y-2">
          {pos.length === 0 && <Card className="p-8 text-center text-muted-foreground">No purchase orders yet</Card>}
          {pos.map((p) => (
            <Card key={p.id} className="p-4" data-testid={`po-${p.id}`}>
              <div className="flex items-center justify-between flex-wrap gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold">{p.po_no}</span>
                    <Badge className={p.status === "received" ? "bg-emerald-600" : ""} variant={p.status === "received" ? "default" : "outline"}>
                      {p.status}
                    </Badge>
                  </div>
                  <div className="text-sm text-muted-foreground">{p.vendor_name} · {p.items.length} items · <span className="mono font-semibold">₹{p.total.toFixed(2)}</span></div>
                </div>
                {p.status === "sent" && (
                  <div className="flex gap-2">
                    <Button data-testid={`po-whatsapp-${p.id}`} size="sm" variant="outline" onClick={() => shareWhatsApp(p)} className="text-emerald-700 border-emerald-500/40 hover:bg-emerald-50">
                      <MessageCircle className="h-4 w-4" /> WhatsApp
                    </Button>
                    <Button data-testid={`po-receive-${p.id}`} size="sm" onClick={() => receivePO(p)}>
                      <CheckCircle2 className="h-4 w-4" /> Receive & GRN
                    </Button>
                  </div>
                )}
                {p.vendor_accepted && (
                  <Badge className="bg-emerald-600 text-white">Vendor ACK ✓</Badge>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === "grns" && (
        <div className="space-y-2">
          {grns.length === 0 && <Card className="p-8 text-center text-muted-foreground">No GRNs recorded</Card>}
          {grns.map((g) => (
            <Card key={g.id} className="p-4" data-testid={`grn-${g.id}`}>
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <Package className="h-4 w-4 text-primary" />
                    <span className="font-mono font-bold">{g.grn_no}</span>
                    <span className="text-xs text-muted-foreground">ref {g.po_no}</span>
                  </div>
                  <div className="text-sm">{g.vendor_name} · Received by {g.received_by}</div>
                </div>
                <div className="text-xs text-muted-foreground mono">{new Date(g.received_at).toLocaleString()}</div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
