import { useEffect, useState } from "react";
import { api, getUser } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Calendar, LogIn, LogOut } from "lucide-react";
import { toast } from "sonner";

export default function Attendance() {
  const { t } = useI18n();
  const user = getUser();
  const [records, setRecords] = useState([]);
  const [busy, setBusy] = useState(false);

  const load = async () => { const { data } = await api.get("/attendance"); setRecords(data); };
  useEffect(() => { load(); }, []);

  const active = records.find((r) => r.user_id === user?.id && !r.check_out);

  const doAction = async () => {
    setBusy(true);
    try {
      if (active) { await api.post("/attendance/check-out"); toast.success("Checked out"); }
      else { await api.post("/attendance/check-in"); toast.success("Checked in"); }
      load();
    } catch (e) { toast.error(e?.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  return (
    <div className="space-y-6" data-testid="attendance-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Calendar className="h-6 w-6" /> {t("attendance")}</h1>
      </div>

      <Card className="p-6 flex items-center justify-between flex-wrap gap-4">
        <div>
          <div className="text-sm text-muted-foreground">Current status</div>
          <div className="text-2xl font-bold">
            {active ? <span className="text-emerald-600">On shift</span> : <span className="text-muted-foreground">Off shift</span>}
          </div>
          {active && <div className="text-xs text-muted-foreground mono mt-1">Since {new Date(active.check_in).toLocaleTimeString()}</div>}
        </div>
        <Button
          data-testid="attendance-toggle-btn"
          onClick={doAction}
          disabled={busy}
          size="lg"
          className={`h-14 px-8 text-base tactile ${active ? "bg-destructive hover:bg-destructive/90" : ""}`}
        >
          {active ? <><LogOut className="h-5 w-5" /> {t("check_out")}</> : <><LogIn className="h-5 w-5" /> {t("check_in")}</>}
        </Button>
      </Card>

      <div>
        <div className="text-xs uppercase text-muted-foreground tracking-widest mb-2">Recent</div>
        <div className="space-y-2">
          {records.slice(0, 20).map((r) => (
            <Card key={r.id} className="p-3 flex items-center justify-between text-sm" data-testid={`att-${r.id}`}>
              <div>
                <div className="font-medium">{r.user_name}</div>
                <div className="text-xs text-muted-foreground capitalize">{r.role}</div>
              </div>
              <div className="text-right mono text-xs text-muted-foreground">
                <div>{new Date(r.check_in).toLocaleString()}</div>
                {r.check_out && <div>→ {new Date(r.check_out).toLocaleTimeString()} · {r.hours}h</div>}
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
