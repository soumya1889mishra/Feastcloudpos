import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Building2, Store, TrendingUp } from "lucide-react";

export default function Organization() {
  const [data, setData] = useState(null);
  const [report, setReport] = useState(null);

  useEffect(() => {
    api.get("/organization").then((r) => setData(r.data));
    api.get("/reports/cross-outlet").then((r) => setReport(r.data));
  }, []);

  if (!data) return <div className="py-12 text-center text-muted-foreground">Loading…</div>;

  const { organization, outlets } = data;

  return (
    <div className="space-y-6" data-testid="organization-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Building2 className="h-6 w-6" /> Organization</h1>
        <p className="text-muted-foreground text-sm">Company · Brand · Outlet hierarchy</p>
      </div>

      <Card className="p-6">
        <div className="text-xs uppercase text-muted-foreground tracking-widest mb-1">Company</div>
        <div className="text-2xl font-bold">{organization.name}</div>
        <div className="mt-4 grid sm:grid-cols-2 gap-3">
          {organization.brands.map((b) => (
            <div key={b.id} className="p-3 rounded-lg bg-muted/50 border border-border">
              <div className="text-[10px] uppercase text-muted-foreground">Brand</div>
              <div className="font-semibold">{b.name}</div>
              <div className="text-xs text-muted-foreground mono mt-1">
                {outlets.filter((o) => o.brand_id === b.id).length} outlets
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div>
        <div className="text-sm font-semibold mb-2 flex items-center gap-2"><Store className="h-4 w-4" /> Outlets</div>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
          {outlets.map((o) => (
            <Card key={o.id} className="p-4" data-testid={`outlet-${o.id}`}>
              <div className="font-semibold">{o.name}</div>
              <div className="text-xs text-muted-foreground mt-1">{o.city} · <span className="uppercase">{o.type}</span></div>
              <div className="text-[10px] font-mono text-muted-foreground mt-2">GST: {o.gst}</div>
            </Card>
          ))}
        </div>
      </div>

      {report && (
        <div>
          <div className="text-sm font-semibold mb-2 flex items-center gap-2"><TrendingUp className="h-4 w-4" /> Cross-outlet performance</div>
          <Card>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-xs uppercase text-muted-foreground bg-muted/40">
                  <tr>
                    <th className="text-left px-4 py-3">Outlet</th>
                    <th className="text-left px-4 py-3">City</th>
                    <th className="text-right px-4 py-3">Orders</th>
                    <th className="text-right px-4 py-3">Revenue</th>
                    <th className="text-right px-4 py-3">AOV</th>
                  </tr>
                </thead>
                <tbody>
                  {report.outlets.map((r) => (
                    <tr key={r.outlet_id} className="border-t border-border" data-testid={`report-row-${r.outlet_id}`}>
                      <td className="px-4 py-3 font-medium">{r.outlet_name}</td>
                      <td className="px-4 py-3 text-muted-foreground">{r.city}</td>
                      <td className="px-4 py-3 text-right mono">{r.orders}</td>
                      <td className="px-4 py-3 text-right mono font-bold text-primary">₹{r.revenue.toFixed(0)}</td>
                      <td className="px-4 py-3 text-right mono">₹{r.aov.toFixed(0)}</td>
                    </tr>
                  ))}
                  <tr className="border-t-2 border-border bg-muted/30">
                    <td className="px-4 py-3 font-bold" colSpan={2}>Total</td>
                    <td className="px-4 py-3 text-right mono font-bold">{report.total_orders}</td>
                    <td className="px-4 py-3 text-right mono font-bold text-primary">₹{report.total_revenue.toFixed(0)}</td>
                    <td className="px-4 py-3 text-right mono font-bold">₹{(report.total_revenue / Math.max(report.total_orders, 1)).toFixed(0)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
