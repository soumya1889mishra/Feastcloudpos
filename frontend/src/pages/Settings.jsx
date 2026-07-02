import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Settings as SettingsIcon, Radio, ExternalLink } from "lucide-react";
import { toast } from "sonner";

export default function Settings() {
  const [agg, setAgg] = useState({ swiggy_online: true, zomato_online: true });
  const backend = process.env.REACT_APP_BACKEND_URL;

  useEffect(() => { api.get("/settings/aggregator").then((r) => setAgg(r.data)); }, []);

  const toggle = async (key) => {
    const next = { ...agg, [key]: !agg[key] };
    setAgg(next);
    try {
      await api.patch("/settings/aggregator", next);
      toast.success(`${key.replace("_online", "").toUpperCase()} ${next[key] ? "ONLINE" : "OFFLINE"}`);
    } catch { toast.error("Failed"); setAgg(agg); }
  };

  return (
    <div className="space-y-6 max-w-3xl" data-testid="settings-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><SettingsIcon className="h-6 w-6" /> Settings</h1>
        <p className="text-muted-foreground text-sm">Aggregator connectivity, webhook endpoints</p>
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
        <div className="text-[10px] text-muted-foreground mt-2">
          Configure HMAC secrets in backend .env (<span className="font-mono">SWIGGY_WEBHOOK_SECRET</span>, <span className="font-mono">ZOMATO_WEBHOOK_SECRET</span>) and update signature validation in the webhook handlers for production.
        </div>
      </Card>
    </div>
  );
}
