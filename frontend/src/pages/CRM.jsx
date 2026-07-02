import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { Users, Star, MessageSquare, Plus, Phone } from "lucide-react";
import { toast } from "sonner";

export default function CRM() {
  const [customers, setCustomers] = useState([]);
  const [feedback, setFeedback] = useState([]);
  const [tab, setTab] = useState("customers");
  const [showFb, setShowFb] = useState(false);
  const [fb, setFb] = useState({ customer_name: "", phone: "", rating: 5, comment: "" });

  const load = async () => {
    const [c, f] = await Promise.all([api.get("/customers"), api.get("/feedback")]);
    setCustomers(c.data); setFeedback(f.data);
  };
  useEffect(() => { load(); }, []);

  const saveFb = async () => {
    if (!fb.comment.trim()) return toast.error("Add a comment");
    try {
      await api.post("/feedback", fb);
      toast.success("Feedback saved");
      setShowFb(false); setFb({ customer_name: "", phone: "", rating: 5, comment: "" });
      load();
    } catch { toast.error("Failed"); }
  };

  const avgRating = feedback.length ? (feedback.reduce((s, f) => s + f.rating, 0) / feedback.length).toFixed(1) : "—";

  return (
    <div className="space-y-6" data-testid="crm-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><Users className="h-6 w-6" /> CRM & Loyalty</h1>
        <p className="text-muted-foreground text-sm">Customer relationships, feedback, campaigns</p>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Total customers</div><div className="text-3xl mono font-bold">{customers.length}</div></Card>
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Avg rating</div><div className="text-3xl mono font-bold flex items-center gap-2">{avgRating} <Star className="h-5 w-5 fill-accent text-accent" /></div></Card>
        <Card className="p-4"><div className="text-xs uppercase text-muted-foreground">Total feedback</div><div className="text-3xl mono font-bold">{feedback.length}</div></Card>
      </div>

      <div className="flex items-center justify-between">
        <div className="flex gap-2">
          {["customers", "feedback"].map((k) => (
            <button key={k} onClick={() => setTab(k)} data-testid={`crm-tab-${k}`}
              className={`px-4 py-2 rounded-lg text-sm font-medium capitalize tactile ${tab === k ? "bg-primary text-primary-foreground" : "bg-card border border-border"}`}>{k}</button>
          ))}
        </div>
        <Dialog open={showFb} onOpenChange={setShowFb}>
          <DialogTrigger asChild>
            <Button data-testid="add-feedback-btn" variant="outline"><Plus className="h-4 w-4" /> Feedback</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader><DialogTitle>Add customer feedback</DialogTitle></DialogHeader>
            <div className="space-y-3">
              <Input placeholder="Customer name" value={fb.customer_name} onChange={(e) => setFb({ ...fb, customer_name: e.target.value })} data-testid="fb-name" />
              <Input placeholder="Phone (optional)" value={fb.phone} onChange={(e) => setFb({ ...fb, phone: e.target.value })} data-testid="fb-phone" />
              <div>
                <div className="text-xs mb-1">Rating</div>
                <div className="flex gap-1">
                  {[1, 2, 3, 4, 5].map((r) => (
                    <button key={r} onClick={() => setFb({ ...fb, rating: r })} data-testid={`fb-star-${r}`} className="text-2xl">
                      <Star className={`h-6 w-6 ${r <= fb.rating ? "fill-accent text-accent" : "text-muted-foreground"}`} />
                    </button>
                  ))}
                </div>
              </div>
              <Textarea placeholder="Comment" rows={3} value={fb.comment} onChange={(e) => setFb({ ...fb, comment: e.target.value })} data-testid="fb-comment" />
            </div>
            <DialogFooter><Button onClick={saveFb} data-testid="fb-save">Save</Button></DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      {tab === "customers" && (
        <div className="space-y-2">
          {customers.map((c) => (
            <Card key={c.id} className="p-4 flex items-center justify-between flex-wrap gap-3" data-testid={`cust-${c.id}`}>
              <div>
                <div className="font-semibold">{c.name}</div>
                <div className="text-xs text-muted-foreground flex items-center gap-1"><Phone className="h-3 w-3" /> {c.phone}</div>
              </div>
              <div className="flex gap-6 text-right">
                <div><div className="text-[10px] uppercase text-muted-foreground">Visits</div><div className="mono font-bold">{c.visits}</div></div>
                <div><div className="text-[10px] uppercase text-muted-foreground">Spend</div><div className="mono font-bold">₹{c.total_spend}</div></div>
                <div><div className="text-[10px] uppercase text-muted-foreground">Points</div><div className="mono font-bold text-primary">{c.loyalty_points}</div></div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === "feedback" && (
        <div className="space-y-2">
          {feedback.length === 0 && <Card className="p-8 text-center text-muted-foreground">No feedback yet — capture guest reviews with the button above</Card>}
          {feedback.map((f) => (
            <Card key={f.id} className="p-4" data-testid={`fb-${f.id}`}>
              <div className="flex items-center justify-between mb-2">
                <div className="font-semibold flex items-center gap-2"><MessageSquare className="h-4 w-4 text-primary" /> {f.customer_name}</div>
                <div className="flex gap-0.5">{[1, 2, 3, 4, 5].map((r) => <Star key={r} className={`h-4 w-4 ${r <= f.rating ? "fill-accent text-accent" : "text-muted-foreground/30"}`} />)}</div>
              </div>
              <div className="text-sm">{f.comment}</div>
              <div className="text-xs text-muted-foreground mono mt-1">{new Date(f.created_at).toLocaleString()}</div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
