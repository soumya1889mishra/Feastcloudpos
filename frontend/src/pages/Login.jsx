import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { auth, setSession } from "@/lib/api";
import { useI18n, LANGS } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { toast } from "sonner";
import { ChefHat, Utensils, Sparkles, Shield, Loader2 } from "lucide-react";

const ROLE_ICONS = {
  owner: "👑", manager: "🧭", chef: "🍳", cashier: "🧾",
  cleaner: "🧽", helper: "🥕", storekeeper: "📦",
};

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [accounts, setAccounts] = useState([]);
  const [demoPw, setDemoPw] = useState("demo1234");
  const { t, lang, setLang } = useI18n();
  const nav = useNavigate();

  useEffect(() => {
    auth.demoAccounts().then((d) => { setAccounts(d.accounts); setDemoPw(d.password); }).catch(() => {});
  }, []);

  const doLogin = async (em, pw) => {
    setLoading(true);
    try {
      const { token, user } = await auth.login(em, pw);
      setSession(token, user);
      toast.success(`${t("hello")}, ${user.name}`);
      nav(user.role === "chef" ? "/kds" : user.role === "cashier" ? "/pos" : (user.role === "owner" || user.role === "manager") ? "/dashboard" : "/tasks");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-5 bg-background">
      {/* Left panel */}
      <div className="lg:col-span-2 relative hidden lg:flex flex-col justify-between p-10 text-white overflow-hidden">
        <div
          className="absolute inset-0"
          style={{
            backgroundImage:
              "linear-gradient(135deg, rgba(231, 76, 60, 0.94), rgba(192, 57, 43, 0.94)), url('https://images.unsplash.com/photo-1615885108069-7d5bef9a7e22?crop=entropy&cs=srgb&fm=jpg&q=85')",
            backgroundSize: "cover",
            backgroundPosition: "center",
          }}
        />
        <div className="relative z-10">
          <div className="flex items-center gap-3 mb-8">
            <div className="h-11 w-11 rounded-xl bg-white/15 backdrop-blur grid place-items-center font-bold text-lg">Fc</div>
            <div className="text-lg font-semibold tracking-tight">FeastCloud <span className="opacity-80 font-normal text-sm">OS</span></div>
          </div>
          <h1 className="text-4xl xl:text-5xl font-bold leading-tight mb-4" style={{ fontFamily: "Outfit" }}>
            Staff-first.<br />
            <span className="text-secondary" style={{ color: "#ff6b35" }}>Voice-first.</span><br />
            AI-powered.
          </h1>
          <p className="text-white/85 text-base leading-relaxed max-w-md">{t("tagline")}</p>
        </div>
        <div className="relative z-10 grid grid-cols-3 gap-4 pt-8">
          {[{icon: ChefHat, label: "KDS"}, {icon: Utensils, label: "POS"}, {icon: Sparkles, label: "AI Voice"}].map((f, i) => (
            <div key={i} className="bg-white/10 backdrop-blur rounded-xl p-3 border border-white/15">
              <f.icon className="h-5 w-5 mb-1.5" />
              <div className="text-xs font-medium">{f.label}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Right panel */}
      <div className="lg:col-span-3 flex items-center justify-center p-6 lg:p-12 grain-bg">
        <div className="w-full max-w-xl">
          <div className="flex justify-end mb-6 gap-2">
            {LANGS.map((l) => (
              <button
                key={l.code}
                data-testid={`login-lang-${l.code}`}
                onClick={() => setLang(l.code)}
                className={`px-3 py-1 rounded-full text-xs font-medium border ${lang === l.code ? "bg-primary text-primary-foreground border-primary" : "border-border text-muted-foreground"}`}
              >{l.label}</button>
            ))}
          </div>

          <h2 className="text-3xl font-bold tracking-tight mb-2">{t("login")}</h2>
          <p className="text-muted-foreground mb-6">{t("demo_hint")}</p>

          <Card className="p-5 mb-6">
            <div className="flex items-center gap-2 mb-4">
              <Shield className="h-4 w-4 text-primary" />
              <div className="text-sm font-semibold">{t("demo_accounts")}</div>
              <div className="ml-auto text-xs text-muted-foreground font-mono">pw: {demoPw}</div>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {accounts.map((a) => (
                <button
                  key={a.id}
                  data-testid={`demo-login-${a.role}`}
                  onClick={() => doLogin(a.email, demoPw)}
                  disabled={loading}
                  className="text-left p-3 rounded-lg border border-border hover:border-primary hover:bg-primary/5 transition-colors tactile"
                >
                  <div className="text-lg mb-0.5">{ROLE_ICONS[a.role]}</div>
                  <div className="text-xs font-semibold capitalize">{a.role}</div>
                  <div className="text-[10px] text-muted-foreground truncate">{a.name}</div>
                </button>
              ))}
            </div>
          </Card>

          <Card className="p-5">
            <div className="text-sm font-semibold mb-3">Or sign in with email</div>
            <form
              onSubmit={(e) => { e.preventDefault(); doLogin(email, password); }}
              className="space-y-3"
            >
              <Input data-testid="login-email" placeholder={t("email")} value={email} onChange={(e) => setEmail(e.target.value)} />
              <Input data-testid="login-password" placeholder={t("password")} type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
              <Button data-testid="login-submit" type="submit" disabled={loading} className="w-full tactile">
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : t("login")}
              </Button>
            </form>
          </Card>

          <div className="text-center mt-6 text-sm text-muted-foreground">
            New to FeastCloud?{" "}
            <a href="/signup" data-testid="signup-link" className="text-primary font-semibold hover:underline">
              Create your outlet →
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
