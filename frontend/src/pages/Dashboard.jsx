import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, BarChart, Bar } from "recharts";
import { TrendingUp, IndianRupee, ShoppingBag, AlertTriangle, ListTodo, Sparkles, RefreshCw, AlertOctagon } from "lucide-react";
import ReactMarkdown from "react-markdown";

export default function Dashboard() {
  const { t } = useI18n();
  const [d, setD] = useState(null);
  const [insights, setInsights] = useState("");
  const [loadingInsights, setLoadingInsights] = useState(false);
  const [dlq, setDlq] = useState([]);

  const loadInsights = async () => {
    setLoadingInsights(true);
    try { const { data } = await api.get("/dashboard/insights"); setInsights(data.insights); }
    catch { setInsights("Could not fetch insights"); }
    finally { setLoadingInsights(false); }
  };

  useEffect(() => {
    api.get("/dashboard/summary").then((r) => setD(r.data));
    api.get("/webhooks/dlq").then((r) => setDlq(r.data)).catch(() => {});
  }, []);

  const redrive = async (id) => {
    try { await api.post(`/webhooks/dlq/${id}/redrive`); setDlq(dlq.filter((x) => x.id !== id)); }
    catch { /* ignore */ }
  };

  if (!d) return <div className="py-16 text-center text-muted-foreground">Loading…</div>;

  const stats = [
    { label: t("revenue_today"), value: `₹${d.revenue_today.toFixed(0)}`, icon: IndianRupee, tone: "bg-primary/10 text-primary" },
    { label: t("orders_today"), value: d.orders_today, icon: ShoppingBag, tone: "bg-accent/20 text-amber-700" },
    { label: t("open_tasks"), value: `${d.tasks_done}/${d.tasks_total}`, icon: ListTodo, tone: "bg-emerald-500/10 text-emerald-600" },
    { label: t("low_stock"), value: d.low_stock_count, icon: AlertTriangle, tone: "bg-destructive/10 text-destructive" },
  ];

  const statusData = Object.entries(d.orders_by_status || {}).map(([k, v]) => ({ status: k, count: v }));

  return (
    <div className="space-y-6" data-testid="dashboard-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><TrendingUp className="h-6 w-6 text-primary" /> {t("dashboard")}</h1>
        <p className="text-muted-foreground text-sm">Cross-outlet operational health</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {stats.map((s, i) => (
          <Card key={i} className="p-5" data-testid={`stat-${i}`}>
            <div className={`h-9 w-9 rounded-lg ${s.tone} grid place-items-center mb-3`}>
              <s.icon className="h-4 w-4" />
            </div>
            <div className="text-xs text-muted-foreground uppercase tracking-widest">{s.label}</div>
            <div className="text-2xl mono font-bold mt-0.5">{s.value}</div>
          </Card>
        ))}
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Card className="p-5 lg:col-span-2">
          <div className="text-sm font-semibold mb-3">Revenue trend (7d)</div>
          {d.trend.length === 0 ? (
            <div className="h-56 grid place-items-center text-sm text-muted-foreground">No data yet — place a few orders to see the trend</div>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={d.trend}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="date" fontSize={10} />
                <YAxis fontSize={10} />
                <Tooltip />
                <Line type="monotone" dataKey="revenue" stroke="hsl(12, 68%, 49%)" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card className="p-5">
          <div className="text-sm font-semibold mb-3">Orders by status</div>
          {statusData.length === 0 ? (
            <div className="h-56 grid place-items-center text-sm text-muted-foreground">—</div>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={statusData}>
                <XAxis dataKey="status" fontSize={10} />
                <YAxis fontSize={10} />
                <Tooltip />
                <Bar dataKey="count" fill="hsl(40, 92%, 57%)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>

      <Card className="p-5">
        <div className="text-sm font-semibold mb-3 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-primary" /> Low stock alerts
        </div>
        {d.low_stock_items.length === 0 ? (
          <div className="text-sm text-muted-foreground">All items above reorder level ✓</div>
        ) : (
          <div className="grid sm:grid-cols-2 gap-2">
            {d.low_stock_items.map((i) => (
              <div key={i.id} className="flex items-center justify-between p-3 rounded bg-primary/5 border border-primary/20">
                <div className="text-sm font-medium">{i.name}</div>
                <div className="mono text-sm"><span className="text-primary font-bold">{i.stock}</span> / {i.reorder_level} {i.unit}</div>
              </div>
            ))}
          </div>
        )}
      </Card>
      <Card className="p-5 border-primary/40 bg-gradient-to-br from-primary/5 to-accent/5" data-testid="insights-card">
        <div className="flex items-center justify-between mb-3">
          <div className="text-sm font-semibold flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-primary" /> AI daily brief
          </div>
          <Button size="sm" variant="outline" onClick={loadInsights} disabled={loadingInsights} data-testid="insights-generate-btn">
            <RefreshCw className={`h-3.5 w-3.5 ${loadingInsights ? "animate-spin" : ""}`} /> {insights ? "Refresh" : "Generate"}
          </Button>
        </div>
        {insights ? (
          <div className="prose prose-sm max-w-none [&>*]:leading-relaxed">
            <ReactMarkdown>{insights}</ReactMarkdown>
          </div>
        ) : (
          <div className="text-sm text-muted-foreground italic">Click Generate to get a natural-language brief from AI (revenue, wastage, variance, top actions).</div>
        )}
      </Card>

      {dlq.length > 0 && (
        <Card className="p-5 border-destructive/40 bg-destructive/5" data-testid="dlq-card">
          <div className="text-sm font-semibold flex items-center gap-2 mb-3 text-destructive">
            <AlertOctagon className="h-4 w-4" /> Webhook DLQ · {dlq.length} pending
          </div>
          <div className="space-y-2">
            {dlq.slice(0, 5).map((e) => (
              <div key={e.id} className="flex items-center justify-between p-2 rounded bg-card border border-border">
                <div>
                  <div className="text-sm font-medium uppercase mono">{e.source} · {e.reason}</div>
                  <div className="text-[10px] text-muted-foreground mono">{new Date(e.created_at).toLocaleString()}</div>
                </div>
                <Button size="sm" variant="outline" onClick={() => redrive(e.id)} data-testid={`dlq-redrive-${e.id}`}>Redrive</Button>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
