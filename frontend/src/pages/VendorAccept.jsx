import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import axios from "axios";
import { API } from "@/lib/api";
import { CheckCircle2, XCircle, Loader2, Package } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function VendorAccept() {
  const { poId } = useParams();
  const [params] = useSearchParams();
  const token = params.get("token");
  const [state, setState] = useState("idle"); // idle | loading | ok | err
  const [result, setResult] = useState(null);

  const accept = async () => {
    setState("loading");
    try {
      const { data } = await axios.post(`${API}/vendor/accept/${poId}?token=${token}`);
      setResult(data); setState("ok");
    } catch (e) { setResult({ error: e?.response?.data?.detail || "Failed" }); setState("err"); }
  };

  useEffect(() => { if (poId && token) accept(); }, [poId, token]);

  return (
    <div className="min-h-screen grid place-items-center bg-background grain-bg p-4" data-testid="vendor-accept-page">
      <div className="max-w-md w-full bg-card rounded-2xl border border-border shadow-lg p-8 text-center">
        <div className="h-14 w-14 rounded-2xl bg-primary/10 grid place-items-center mx-auto mb-4">
          <Package className="h-7 w-7 text-primary" />
        </div>
        <div className="text-xs uppercase tracking-widest text-muted-foreground mb-1">FeastCloud Vendor Portal</div>
        <h1 className="text-2xl font-bold tracking-tight mb-4">Purchase Order Confirmation</h1>

        {state === "loading" && <Loader2 className="h-6 w-6 animate-spin mx-auto text-primary" />}
        {state === "ok" && (
          <div className="space-y-3">
            <CheckCircle2 className="h-16 w-16 text-emerald-600 mx-auto" />
            <div className="text-xl font-bold">Accepted</div>
            <div className="text-sm text-muted-foreground">You have confirmed PO <span className="font-mono font-bold">{result?.po_no}</span></div>
            <div className="text-xs text-muted-foreground">The buyer has been notified. Please dispatch as per agreed schedule.</div>
          </div>
        )}
        {state === "err" && (
          <div className="space-y-3">
            <XCircle className="h-16 w-16 text-destructive mx-auto" />
            <div className="text-lg font-semibold">Could not confirm</div>
            <div className="text-sm text-muted-foreground">{result?.error}</div>
            <Button onClick={accept} variant="outline">Retry</Button>
          </div>
        )}
      </div>
    </div>
  );
}
