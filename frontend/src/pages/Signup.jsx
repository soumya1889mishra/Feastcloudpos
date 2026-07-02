import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, setSession } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { toast } from "sonner";
import { Loader2, Store, ArrowLeft, Sparkles } from "lucide-react";

export default function Signup() {
  const [form, setForm] = useState({
    company_name: "", outlet_name: "", owner_name: "", email: "", password: "", city: "",
  });
  const [loading, setLoading] = useState(false);
  const nav = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    if (form.password.length < 6) return toast.error("Password min 6 chars");
    setLoading(true);
    try {
      const { data } = await api.post("/auth/signup", form);
      setSession(data.token, data.user);
      toast.success(`Welcome, ${data.user.name}!`);
      nav("/onboarding");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Signup failed");
    } finally { setLoading(false); }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-5 bg-background">
      <div className="lg:col-span-2 relative hidden lg:flex flex-col justify-between p-10 text-white overflow-hidden">
        <div
          className="absolute inset-0"
          style={{
            backgroundImage:
              "linear-gradient(135deg, rgba(231, 76, 60, 0.94), rgba(192, 57, 43, 0.94)), url('https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?crop=entropy&cs=srgb&fm=jpg&q=85')",
            backgroundSize: "cover", backgroundPosition: "center",
          }}
        />
        <div className="relative z-10">
          <Link to="/login" className="inline-flex items-center gap-2 text-white/90 text-sm hover:text-white">
            <ArrowLeft className="h-4 w-4" /> Back to sign in
          </Link>
          <div className="flex items-center gap-3 mb-8 mt-8">
            <div className="h-11 w-11 rounded-xl bg-white/15 backdrop-blur grid place-items-center font-bold text-lg">Fc</div>
            <div className="text-lg font-semibold tracking-tight">FeastCloud <span className="opacity-80 font-normal text-sm">OS</span></div>
          </div>
          <h1 className="text-4xl xl:text-5xl font-bold leading-tight mb-4" style={{ fontFamily: "Outfit" }}>
            Your outlet.<br />
            <span style={{ color: "#F8B02B" }}>Your dashboard.</span><br />
            Your data.
          </h1>
          <p className="text-white/85 text-base leading-relaxed max-w-md">
            Each outlet you onboard gets a fully isolated tenant — your menu, orders, staff, and reports stay yours. Setup in under 5 minutes.
          </p>
        </div>
        <div className="relative z-10 space-y-2 text-sm text-white/90">
          {[
            "Fully isolated multi-tenant data",
            "Trilingual staff UI (EN + हिन्दी + தமிழ்)",
            "AI voice + insights included",
            "Free during preview",
          ].map((s) => (
            <div key={s} className="flex items-center gap-2">
              <Sparkles className="h-3.5 w-3.5" /> {s}
            </div>
          ))}
        </div>
      </div>

      <div className="lg:col-span-3 flex items-center justify-center p-6 lg:p-12 grain-bg">
        <div className="w-full max-w-lg">
          <div className="mb-6">
            <h2 className="text-3xl font-bold tracking-tight">Create your outlet</h2>
            <p className="text-muted-foreground text-sm">You&apos;ll get your own isolated dashboard and can invite your team next.</p>
          </div>

          <Card className="p-6">
            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="text-xs uppercase text-muted-foreground tracking-wider">Company / Restaurant Group</label>
                <Input
                  data-testid="signup-company"
                  placeholder="e.g. Spice Route Foods Pvt Ltd"
                  value={form.company_name}
                  onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs uppercase text-muted-foreground tracking-wider">First outlet name</label>
                  <Input
                    data-testid="signup-outlet"
                    placeholder="e.g. Spice Route - Koramangala"
                    value={form.outlet_name}
                    onChange={(e) => setForm({ ...form, outlet_name: e.target.value })}
                    required
                  />
                </div>
                <div>
                  <label className="text-xs uppercase text-muted-foreground tracking-wider">City</label>
                  <Input
                    data-testid="signup-city"
                    placeholder="Bengaluru"
                    value={form.city}
                    onChange={(e) => setForm({ ...form, city: e.target.value })}
                  />
                </div>
              </div>
              <div>
                <label className="text-xs uppercase text-muted-foreground tracking-wider">Your name (owner)</label>
                <Input
                  data-testid="signup-owner"
                  placeholder="Your full name"
                  value={form.owner_name}
                  onChange={(e) => setForm({ ...form, owner_name: e.target.value })}
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs uppercase text-muted-foreground tracking-wider">Email</label>
                  <Input
                    data-testid="signup-email"
                    type="email"
                    placeholder="you@yourcafe.in"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    required
                  />
                </div>
                <div>
                  <label className="text-xs uppercase text-muted-foreground tracking-wider">Password</label>
                  <Input
                    data-testid="signup-password"
                    type="password"
                    placeholder="min 6 chars"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    required
                  />
                </div>
              </div>
              <Button data-testid="signup-submit" type="submit" disabled={loading} className="w-full h-11 tactile">
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <><Store className="h-4 w-4" /> Create outlet & continue</>}
              </Button>
              <div className="text-center text-sm text-muted-foreground">
                Already have an account? <Link to="/login" className="text-primary font-semibold hover:underline">Sign in</Link>
              </div>
            </form>
          </Card>
        </div>
      </div>
    </div>
  );
}
