import { useEffect, useState } from "react";
import { api, API } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { IndianRupee, Download, Clock } from "lucide-react";

export default function Payroll() {
  const [rows, setRows] = useState([]);

  useEffect(() => { api.get("/payroll").then((r) => setRows(r.data)); }, []);

  const totals = rows.reduce((a, r) => ({
    hours: a.hours + r.hours, gross: a.gross + r.gross, pf: a.pf + r.pf, esi: a.esi + r.esi, net: a.net + r.net,
  }), { hours: 0, gross: 0, pf: 0, esi: 0, net: 0 });

  const downloadCsv = async () => {
    const token = localStorage.getItem("ros_token");
    const res = await fetch(`${API}/payroll/export.csv`, { headers: { Authorization: `Bearer ${token}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `payroll-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6" data-testid="payroll-page">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><IndianRupee className="h-6 w-6" /> Payroll</h1>
          <p className="text-muted-foreground text-sm">Attendance-based · PF 12% · ESI 0.75%</p>
        </div>
        <Button data-testid="export-payroll-btn" onClick={downloadCsv}><Download className="h-4 w-4" /> Export CSV</Button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Total staff</div><div className="text-2xl mono font-bold">{rows.length}</div></Card>
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Total hours</div><div className="text-2xl mono font-bold flex items-center gap-1"><Clock className="h-4 w-4" /> {totals.hours.toFixed(1)}</div></Card>
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Gross</div><div className="text-2xl mono font-bold">₹{totals.gross.toFixed(0)}</div></Card>
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Deductions</div><div className="text-2xl mono font-bold text-destructive">₹{(totals.pf + totals.esi).toFixed(0)}</div></Card>
        <Card className="p-4 bg-primary/5"><div className="text-xs uppercase text-muted-foreground">Net payable</div><div className="text-2xl mono font-bold text-primary">₹{totals.net.toFixed(0)}</div></Card>
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-muted-foreground bg-muted/40">
              <tr>
                <th className="text-left px-4 py-3">Employee</th>
                <th className="text-left px-4 py-3">Role</th>
                <th className="text-right px-4 py-3">Shifts</th>
                <th className="text-right px-4 py-3">Hours</th>
                <th className="text-right px-4 py-3">Rate</th>
                <th className="text-right px-4 py-3">Gross</th>
                <th className="text-right px-4 py-3">PF</th>
                <th className="text-right px-4 py-3">ESI</th>
                <th className="text-right px-4 py-3 text-primary">Net</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.user_id} className="border-t border-border" data-testid={`payroll-row-${r.user_id}`}>
                  <td className="px-4 py-3 font-medium">{r.name}</td>
                  <td className="px-4 py-3 text-muted-foreground capitalize">{r.role}</td>
                  <td className="px-4 py-3 text-right mono">{r.shifts}</td>
                  <td className="px-4 py-3 text-right mono">{r.hours}</td>
                  <td className="px-4 py-3 text-right mono">₹{r.rate}</td>
                  <td className="px-4 py-3 text-right mono">₹{r.gross}</td>
                  <td className="px-4 py-3 text-right mono text-muted-foreground">₹{r.pf}</td>
                  <td className="px-4 py-3 text-right mono text-muted-foreground">₹{r.esi}</td>
                  <td className="px-4 py-3 text-right mono font-bold text-primary">₹{r.net}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
