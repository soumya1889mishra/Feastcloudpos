import { NavLink, useNavigate } from "react-router-dom";
import { getUser, clearSession } from "@/lib/api";
import { useI18n, LANGS } from "@/lib/i18n";
import VoiceFab from "@/components/VoiceFab";
import { Utensils, ClipboardList, ScrollText, Package, ChefHat, Calendar, LayoutDashboard, LogOut, ChevronDown, Truck, Users, IndianRupee, Settings, Building2, Factory, UtensilsCrossed, LayoutGrid } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem } from "@/components/ui/dropdown-menu";

const NAV_BY_ROLE = {
  owner:       ["dashboard", "task_feed", "pos", "kds", "tables", "menu_admin", "inventory", "production", "procurement", "crm", "recipes", "attendance", "payroll", "organization", "settings"],
  manager:     ["dashboard", "task_feed", "pos", "kds", "tables", "menu_admin", "inventory", "production", "procurement", "crm", "attendance", "payroll", "settings"],
  chef:        ["task_feed", "kds", "recipes", "inventory", "production"],
  cashier:     ["task_feed", "pos", "kds", "tables", "crm"],
  cleaner:     ["task_feed", "attendance"],
  helper:      ["task_feed", "inventory", "attendance"],
  storekeeper: ["task_feed", "inventory", "procurement", "attendance"],
};

const ROUTES = {
  dashboard:    { to: "/dashboard", icon: LayoutDashboard, key: "dashboard" },
  task_feed:    { to: "/tasks", icon: ClipboardList, key: "task_feed" },
  pos:          { to: "/pos", icon: Utensils, key: "pos" },
  kds:          { to: "/kds", icon: ChefHat, key: "kds" },
  tables:       { to: "/tables", icon: LayoutGrid, key: "tables" },
  menu_admin:   { to: "/menu-admin", icon: UtensilsCrossed, key: "menu_admin" },
  inventory:    { to: "/inventory", icon: Package, key: "inventory" },
  production:   { to: "/production", icon: Factory, key: "production" },
  procurement:  { to: "/procurement", icon: Truck, key: "procurement" },
  crm:          { to: "/crm", icon: Users, key: "crm" },
  recipes:      { to: "/recipes", icon: ScrollText, key: "recipes" },
  attendance:   { to: "/attendance", icon: Calendar, key: "attendance" },
  payroll:      { to: "/payroll", icon: IndianRupee, key: "payroll" },
  organization: { to: "/organization", icon: Building2, key: "organization" },
  settings:     { to: "/settings", icon: Settings, key: "settings" },
};

export default function Layout({ children, dark = false }) {
  const user = getUser();
  const nav = useNavigate();
  const { t, lang, setLang } = useI18n();
  const items = (NAV_BY_ROLE[user?.role] || ["task_feed"]).map((k) => ROUTES[k]);

  const logout = () => { clearSession(); nav("/login"); };

  return (
    <div className={dark ? "dark min-h-screen bg-background" : "min-h-screen bg-background grain-bg"}>
      <header className="border-b border-border bg-card/70 backdrop-blur sticky top-0 z-30" data-testid="app-header">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-primary text-primary-foreground grid place-items-center font-bold shadow-sm">Fc</div>
            <div>
              <div className="font-semibold tracking-tight leading-tight">FeastCloud <span className="text-xs font-normal text-muted-foreground">OS</span></div>
              <div className="text-xs text-muted-foreground leading-tight">{user?.outlet}</div>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-1 overflow-x-auto no-scrollbar">
            {items.map(({ to, icon: Icon, key }) => (
              <NavLink
                key={to}
                to={to}
                data-testid={`nav-${key}`}
                className={({ isActive }) =>
                  `flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    isActive ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-muted"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {t(key)}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button data-testid="lang-switch-btn" variant="outline" size="sm" className="gap-1">
                  {LANGS.find((l) => l.code === lang)?.label}
                  <ChevronDown className="h-3 w-3" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                {LANGS.map((l) => (
                  <DropdownMenuItem key={l.code} onClick={() => setLang(l.code)} data-testid={`lang-${l.code}`}>
                    {l.label}
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>

            <div className="hidden sm:block text-right leading-tight">
              <div className="text-sm font-medium">{user?.name}</div>
              <div className="text-xs text-muted-foreground capitalize">{user?.role}</div>
            </div>

            <Button data-testid="logout-btn" variant="ghost" size="icon" onClick={logout}>
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Mobile nav */}
        <div className="md:hidden border-t border-border overflow-x-auto no-scrollbar">
          <div className="flex gap-1 px-2 py-2 min-w-max">
            {items.map(({ to, icon: Icon, key }) => (
              <NavLink
                key={to}
                to={to}
                data-testid={`mnav-${key}`}
                className={({ isActive }) =>
                  `flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap ${
                    isActive ? "bg-primary/10 text-primary" : "text-muted-foreground bg-muted/40"
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5" />
                {t(key)}
              </NavLink>
            ))}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6" data-testid="app-main">
        {children}
      </main>

      <VoiceFab />
    </div>
  );
}
