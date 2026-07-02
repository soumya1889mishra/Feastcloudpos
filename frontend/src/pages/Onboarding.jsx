import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "sonner";
import { Building2, UtensilsCrossed, UserPlus, CheckCircle2, ChevronRight, Upload, Download } from "lucide-react";

const SAMPLE_CSV = `name,name_hi,category,price,station,veg
Paneer Butter Masala,पनीर बटर मसाला,Mains,320,hot,true
Veg Fried Rice,वेज फ्राइड राइस,Rice,220,hot,true
Chicken 65,चिकन 65,Starters,340,tandoor,false
Kesar Lassi,केसर लस्सी,Beverages,90,beverage,true`;

export default function Onboarding() {
  const nav = useNavigate();
  const [step, setStep] = useState(1);
  const [outlet, setOutlet] = useState("");
  const [csvResult, setCsvResult] = useState(null);
  const [staff, setStaff] = useState({ name: "", email: "", role: "helper", password: "" });
  const [invited, setInvited] = useState([]);

  const saveOutlet = async () => {
    if (!outlet.trim()) return toast.error("Enter outlet name");
    try {
      await api.patch("/onboarding/outlet", { outlet_name: outlet });
      toast.success("Outlet set");
      setStep(2);
    } catch (e) { toast.error(e?.response?.data?.detail || "Failed"); }
  };

  const uploadCsv = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const { data } = await api.post("/onboarding/menu-import", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setCsvResult(data);
      toast.success(`${data.added} items imported`);
    } catch { toast.error("Failed"); }
  };

  const downloadSample = () => {
    const blob = new Blob([SAMPLE_CSV], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "menu-template.csv"; a.click();
    URL.revokeObjectURL(url);
  };

  const inviteStaff = async () => {
    if (!staff.email) return toast.error("Email required");
    try {
      const { data } = await api.post("/onboarding/invite-staff", staff);
      setInvited([...invited, data]);
      toast.success(`Invited ${data.name}`);
      setStaff({ name: "", email: "", role: "helper", password: "" });
    } catch (e) { toast.error(e?.response?.data?.detail || "Failed"); }
  };

  const steps = [
    { n: 1, label: "Outlet", icon: Building2 },
    { n: 2, label: "Menu", icon: UtensilsCrossed },
    { n: 3, label: "Staff", icon: UserPlus },
    { n: 4, label: "Done", icon: CheckCircle2 },
  ];

  return (
    <div className="max-w-3xl mx-auto space-y-6" data-testid="onboarding-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Welcome to FeastCloud</h1>
        <p className="text-muted-foreground text-sm">Get your outlet live in under 5 minutes</p>
      </div>

      <div className="flex items-center gap-2">
        {steps.map((s, i) => (
          <div key={s.n} className="flex items-center gap-2 flex-1">
            <div className={`h-9 w-9 rounded-full grid place-items-center shrink-0 ${
              step >= s.n ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"
            }`}><s.icon className="h-4 w-4" /></div>
            <div className="text-xs font-medium hidden sm:block">{s.label}</div>
            {i < steps.length - 1 && <div className={`flex-1 h-0.5 ${step > s.n ? "bg-primary" : "bg-muted"}`} />}
          </div>
        ))}
      </div>

      {step === 1 && (
        <Card className="p-6 space-y-4">
          <div>
            <div className="text-sm font-semibold mb-1">Outlet name</div>
            <div className="text-xs text-muted-foreground mb-2">Displayed to staff and in printed receipts</div>
            <Input
              data-testid="onboarding-outlet-input"
              placeholder="e.g. FeastCloud - Koramangala"
              value={outlet}
              onChange={(e) => setOutlet(e.target.value)}
            />
          </div>
          <div className="flex justify-end">
            <Button data-testid="onboarding-next-1" onClick={saveOutlet}>
              Next <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </Card>
      )}

      {step === 2 && (
        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-semibold">Import your menu</div>
              <div className="text-xs text-muted-foreground">CSV with columns: name, name_hi, category, price, station, veg</div>
            </div>
            <Button variant="outline" size="sm" onClick={downloadSample} data-testid="onboarding-sample-csv">
              <Download className="h-3.5 w-3.5" /> Sample
            </Button>
          </div>
          <label className="block border-2 border-dashed border-border rounded-lg p-6 text-center cursor-pointer hover:bg-muted/50">
            <Upload className="h-6 w-6 mx-auto mb-2 text-muted-foreground" />
            <div className="text-sm font-medium">Click to upload CSV</div>
            <input type="file" accept=".csv" onChange={uploadCsv} className="hidden" data-testid="onboarding-csv-input" />
          </label>
          {csvResult && (
            <div className="text-sm bg-emerald-500/10 text-emerald-700 rounded p-3">
              ✓ {csvResult.added} items imported successfully
            </div>
          )}
          <div className="flex justify-between">
            <Button variant="ghost" onClick={() => setStep(1)}>Back</Button>
            <Button data-testid="onboarding-next-2" onClick={() => setStep(3)}>
              Next <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </Card>
      )}

      {step === 3 && (
        <Card className="p-6 space-y-4">
          <div>
            <div className="text-sm font-semibold mb-3">Invite your team</div>
            <div className="grid sm:grid-cols-4 gap-2">
              <Input placeholder="Name" value={staff.name} onChange={(e) => setStaff({ ...staff, name: e.target.value })} data-testid="staff-name" />
              <Input placeholder="Email" value={staff.email} onChange={(e) => setStaff({ ...staff, email: e.target.value })} data-testid="staff-email" />
              <select value={staff.role} onChange={(e) => setStaff({ ...staff, role: e.target.value })} className="h-9 px-2 rounded border border-input bg-background text-sm" data-testid="staff-role">
                {["manager", "chef", "cashier", "cleaner", "helper", "storekeeper"].map((r) =>
                  <option key={r} value={r}>{r}</option>
                )}
              </select>
              <Input placeholder="Temp password" value={staff.password} onChange={(e) => setStaff({ ...staff, password: e.target.value })} data-testid="staff-password" />
            </div>
            <Button size="sm" className="mt-3" onClick={inviteStaff} data-testid="staff-invite-btn">
              <UserPlus className="h-3.5 w-3.5" /> Invite
            </Button>
          </div>
          {invited.length > 0 && (
            <div className="space-y-1 text-sm">
              {invited.map((u) => (
                <div key={u.id} className="flex items-center justify-between p-2 rounded bg-muted/50">
                  <div>{u.name} · <span className="text-muted-foreground">{u.email}</span></div>
                  <span className="text-xs uppercase font-mono">{u.role}</span>
                </div>
              ))}
            </div>
          )}
          <div className="flex justify-between">
            <Button variant="ghost" onClick={() => setStep(2)}>Back</Button>
            <Button data-testid="onboarding-next-3" onClick={() => setStep(4)}>
              Finish <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </Card>
      )}

      {step === 4 && (
        <Card className="p-8 text-center space-y-4">
          <CheckCircle2 className="h-16 w-16 text-emerald-600 mx-auto" />
          <div className="text-2xl font-bold">You&apos;re live 🎉</div>
          <div className="text-sm text-muted-foreground">Your outlet, menu, and team are configured. Time to serve.</div>
          <Button data-testid="onboarding-finish" onClick={() => nav("/dashboard")}>Go to Dashboard</Button>
        </Card>
      )}
    </div>
  );
}
