import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { UtensilsCrossed, Plus, Trash2, Edit2, Layers } from "lucide-react";
import { toast } from "sonner";

const emptyItem = () => ({ name: "", name_hi: "", category: "Mains", price: 0, station: "hot", veg: true, modifiers: [] });

export default function MenuAdmin() {
  const [items, setItems] = useState([]);
  const [edit, setEdit] = useState(null);
  const [showMods, setShowMods] = useState(false);

  const load = async () => { const { data } = await api.get("/menu"); setItems(data); };
  useEffect(() => { load(); }, []);

  const save = async () => {
    try {
      if (edit.id) {
        await api.put(`/menu/${edit.id}`, edit);
        toast.success("Updated");
      } else {
        await api.post("/menu", edit);
        toast.success("Created");
      }
      setEdit(null); load();
    } catch (e) { toast.error(e?.response?.data?.detail || "Failed"); }
  };

  const del = async (id) => {
    if (!window.confirm("Delete this item?")) return;
    await api.delete(`/menu/${id}`); toast.success("Deleted"); load();
  };

  const toggleAvail = async (item) => {
    await api.put(`/menu/${item.id}`, { available: !item.available });
    load();
  };

  const addModifierGroup = () => {
    setEdit({ ...edit, modifiers: [...(edit.modifiers || []), { group: "", options: [{ name: "", delta: 0 }] }] });
  };
  const updateGroup = (gi, patch) => {
    const next = [...edit.modifiers];
    next[gi] = { ...next[gi], ...patch };
    setEdit({ ...edit, modifiers: next });
  };
  const addOption = (gi) => {
    const next = [...edit.modifiers];
    next[gi].options.push({ name: "", delta: 0 });
    setEdit({ ...edit, modifiers: next });
  };
  const updateOption = (gi, oi, patch) => {
    const next = [...edit.modifiers];
    next[gi].options[oi] = { ...next[gi].options[oi], ...patch };
    setEdit({ ...edit, modifiers: next });
  };

  return (
    <div className="space-y-6" data-testid="menu-admin-page">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><UtensilsCrossed className="h-6 w-6" /> Menu Management</h1>
          <p className="text-muted-foreground text-sm">Create, edit, price, add-ons and availability</p>
        </div>
        <Button data-testid="add-menu-btn" onClick={() => setEdit(emptyItem())}><Plus className="h-4 w-4" /> New item</Button>
      </div>

      <div className="grid md:grid-cols-2 gap-3">
        {items.map((i) => (
          <Card key={i.id} className={`p-4 ${!i.available ? "opacity-60" : ""}`} data-testid={`menu-row-${i.id}`}>
            <div className="flex items-start gap-3">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <div className={`h-3.5 w-3.5 rounded-sm border ${i.veg ? "border-emerald-600" : "border-red-600"} flex items-center justify-center`}>
                    <div className={`h-1.5 w-1.5 rounded-full ${i.veg ? "bg-emerald-600" : "bg-red-600"}`} />
                  </div>
                  <div className="font-semibold">{i.name}</div>
                  {(i.modifiers?.length > 0) && <span className="text-[10px] bg-accent/20 text-amber-800 px-1.5 py-0.5 rounded-full font-medium">{i.modifiers.length} add-on grp</span>}
                </div>
                <div className="text-xs text-muted-foreground mono">{i.category} · {i.station} · ₹{i.price}</div>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <Switch checked={i.available} onCheckedChange={() => toggleAvail(i)} data-testid={`avail-${i.id}`} />
                <Button size="icon" variant="outline" onClick={() => setEdit({ ...i, modifiers: i.modifiers || [] })} data-testid={`edit-${i.id}`}><Edit2 className="h-3.5 w-3.5" /></Button>
                <Button size="icon" variant="outline" onClick={() => del(i.id)} className="text-destructive"><Trash2 className="h-3.5 w-3.5" /></Button>
              </div>
            </div>
          </Card>
        ))}
      </div>

      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent className="max-w-lg max-h-[85vh] overflow-y-auto">
          <DialogHeader><DialogTitle>{edit?.id ? "Edit" : "New"} menu item</DialogTitle></DialogHeader>
          {edit && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-2">
                <div><label className="text-xs">Name (EN)</label><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} data-testid="menu-name" /></div>
                <div><label className="text-xs">Name (हिन्दी)</label><Input value={edit.name_hi || ""} onChange={(e) => setEdit({ ...edit, name_hi: e.target.value })} data-testid="menu-name-hi" /></div>
                <div><label className="text-xs">Category</label><Input value={edit.category} onChange={(e) => setEdit({ ...edit, category: e.target.value })} data-testid="menu-cat" /></div>
                <div><label className="text-xs">Price ₹</label><Input type="number" value={edit.price} onChange={(e) => setEdit({ ...edit, price: parseFloat(e.target.value) || 0 })} data-testid="menu-price" /></div>
                <div><label className="text-xs">Station</label>
                  <select value={edit.station} onChange={(e) => setEdit({ ...edit, station: e.target.value })} className="w-full h-9 px-2 rounded border border-input bg-background text-sm" data-testid="menu-station">
                    {["hot", "tandoor", "griddle", "cold", "beverage", "main"].map((s) => <option key={s}>{s}</option>)}
                  </select>
                </div>
                <div className="flex items-end gap-2 pb-1">
                  <Switch checked={edit.veg} onCheckedChange={(v) => setEdit({ ...edit, veg: v })} data-testid="menu-veg" />
                  <label className="text-sm">Vegetarian</label>
                </div>
              </div>

              <div className="border-t pt-3">
                <div className="flex items-center justify-between mb-2">
                  <div className="text-sm font-semibold flex items-center gap-1"><Layers className="h-3.5 w-3.5" /> Add-on / Modifier groups</div>
                  <Button size="sm" variant="outline" onClick={addModifierGroup} data-testid="add-mod-group"><Plus className="h-3 w-3" /> Group</Button>
                </div>
                {(edit.modifiers || []).map((g, gi) => (
                  <div key={gi} className="border border-border rounded p-2 mb-2 space-y-2">
                    <Input placeholder="Group name (e.g. Spice Level)" value={g.group} onChange={(e) => updateGroup(gi, { group: e.target.value })} data-testid={`mod-group-${gi}`} />
                    {g.options.map((op, oi) => (
                      <div key={oi} className="grid grid-cols-5 gap-2">
                        <Input placeholder="Option" value={op.name} onChange={(e) => updateOption(gi, oi, { name: e.target.value })} className="col-span-3" />
                        <Input type="number" placeholder="+₹" value={op.delta} onChange={(e) => updateOption(gi, oi, { delta: parseFloat(e.target.value) || 0 })} className="col-span-2" />
                      </div>
                    ))}
                    <Button size="sm" variant="ghost" onClick={() => addOption(gi)}><Plus className="h-3 w-3" /> Option</Button>
                  </div>
                ))}
              </div>
            </div>
          )}
          <DialogFooter><Button onClick={save} data-testid="menu-save">{edit?.id ? "Update" : "Create"}</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
