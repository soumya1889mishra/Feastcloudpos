import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Settings as SettingsIcon, Radio, ExternalLink, Shield, Save } from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

const ALL_MODULES = ["dashboard", "task_feed", "pos", "kds", "tables", "menu_admin", "inventory", "production", "procurement", "crm", "recipes", "attendance", "payroll", "organization", "settings"];
const ROLES = ["manager", "chef", "cashier", "cleaner", "helper", "storekeeper"];

export default function Settings() {
  const [agg, setAgg] = useState({ swiggy_online: true, zomato_online: true });
  const [perms, setPerms] = useState(null);
  const backend = process.env.REACT_APP_BACKEND_URL;

  useEffect(() => {
    api.get("/settings/aggregator").then((r) => setAgg(r.data));
    api.get("/settings/role-permissions").then((r) => setPerms(r.data.modules));
  }, []);

  const toggle = async (key) => {
    const next = { ...agg, [key]: !agg[key] };
    setAgg(next);
    try {
      await api.patch("/settings/aggregator", next);
      toast.success(`${key.replace("_online", "").toUpperCase()} ${next[key] ? "ONLINE" : "OFFLINE"}`);
    } catch { toast.error("Failed"); setAgg(agg); }
  };

  const toggleModule = (role, mod) => {
    const cur = perms[role] || [];
    const next = cur.includes(mod) ? cur.filter((m) => m !== mod) : [...cur, mod];
    setPerms({ ...perms, [role]: next });
  };

  const savePerms = async () => {
    try {
      await api.patch("/settings/role-permissions", { modules: perms });
      toast.success("Role permissions saved");
    } catch { toast.error("Failed"); }
  };

  return (
    <div className="space-y-6 max-w-4xl" data-testid="settings-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><SettingsIcon className="h-6 w-6" /> Settings</h1>
        <p className="text-muted-foreground text-sm">Aggregator connectivity, role access, webhook endpoints</p>
      </div>

      <Card className="p-6">
        <div className="flex items-center gap-2 mb-4">
          <Radio className="h-4 w-4 text-primary" />
          <div className="text-sm font-semibold">Aggregator status</div>
        </div>

        {[
          { key: "swiggy_online", label: "Swiggy", tone: "text-orange-600" },
          { key: "zomato_online", label: "Zomato", tone: "text-red-600" },
        ].map((row) => (
          <div key={row.key} className="flex items-center justify-between py-3 border-t border-border first:border-t-0" data-testid={`agg-row-${row.key}`}>
            <div>
              <div className={`font-semibold ${row.tone}`}>{row.label}</div>
              <div className="text-xs text-muted-foreground">
                {agg[row.key] ? "Accepting incoming orders" : "Marked offline — no new orders will drop"}
              </div>
            </div>
            <Switch checked={agg[row.key]} onCheckedChange={() => toggle(row.key)} data-testid={`agg-toggle-${row.key}`} />
          </div>
        ))}
      </Card>

      {perms && (
        <Card className="p-6" data-testid="role-perms-card">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2"><Shield className="h-4 w-4 text-primary" /> <span className="text-sm font-semibold">Role access</span></div>
            <Button size="sm" onClick={savePerms} data-testid="save-perms-btn"><Save className="h-3.5 w-3.5" /> Save</Button>
          </div>
          <div className="text-xs text-muted-foreground mb-3">Owner controls which modules each role can see. Owner always has access to everything.</div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-muted-foreground uppercase text-[10px]">
                  <th className="text-left px-2 py-2 sticky left-0 bg-card">Module</th>
                  {ROLES.map((r) => <th key={r} className="text-center px-2 py-2 capitalize">{r}</th>)}
                </tr>
              </thead>
              <tbody>
                {ALL_MODULES.map((mod) => (
                  <tr key={mod} className="border-t border-border">
                    <td className="px-2 py-2 font-medium capitalize sticky left-0 bg-card">{mod.replace("_", " ")}</td>
                    {ROLES.map((r) => (
                      <td key={r} className="text-center px-2 py-2">
                        <input
                          type="checkbox"
                          checked={(perms[r] || []).includes(mod)}
                          onChange={() => toggleModule(r, mod)}
                          data-testid={`perm-${r}-${mod}`}
                          className="h-4 w-4 accent-primary cursor-pointer"
                        />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card className="p-6">
        <div className="text-sm font-semibold mb-3">Webhook endpoints</div>
        <div className="text-xs text-muted-foreground mb-3">Share these with your aggregator account manager for order push</div>
        <div className="space-y-2 text-xs font-mono">
          <div className="p-3 rounded bg-muted/60 flex items-center justify-between gap-2">
            <div><span className="text-orange-600 font-bold">POST</span> {backend}/api/webhooks/swiggy</div>
            <a href={`${backend}/api/webhooks/swiggy`} target="_blank" rel="noreferrer"><ExternalLink className="h-3.5 w-3.5" /></a>
          </div>
          <div className="p-3 rounded bg-muted/60 flex items-center justify-between gap-2">
            <div><span className="text-red-600 font-bold">POST</span> {backend}/api/webhooks/zomato</div>
            <a href={`${backend}/api/webhooks/zomato`} target="_blank" rel="noreferrer"><ExternalLink className="h-3.5 w-3.5" /></a>
          </div>
        </div>
      </Card>
    </div>
  );
}
