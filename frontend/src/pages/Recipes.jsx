import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useI18n, loc } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { ScrollText } from "lucide-react";

export default function Recipes() {
  const { t, lang } = useI18n();
  const [recipes, setRecipes] = useState([]);
  const [selected, setSelected] = useState(null);

  useEffect(() => { api.get("/recipes").then((r) => { setRecipes(r.data); setSelected(r.data[0]); }); }, []);

  return (
    <div className="space-y-6" data-testid="recipes-page">
      <div>
        <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2"><ScrollText className="h-6 w-6" /> {t("recipes")}</h1>
        <p className="text-muted-foreground text-sm">Multilingual SOP cards for every station</p>
      </div>

      <div className="grid md:grid-cols-3 gap-6">
        <div className="space-y-2">
          {recipes.map((r) => (
            <button
              key={r.id}
              data-testid={`recipe-${r.id}`}
              onClick={() => setSelected(r)}
              className={`w-full text-left p-3 rounded-lg border transition-all tactile ${
                selected?.id === r.id ? "border-primary bg-primary/5" : "border-border bg-card"
              }`}
            >
              <div className="font-semibold">{loc(r, "name", lang)}</div>
              <div className="text-xs text-muted-foreground mono uppercase">{r.station} · {r.yield_qty}</div>
            </button>
          ))}
        </div>

        {selected && (
          <Card className="md:col-span-2 p-6">
            <div className="mb-4">
              <div className="text-xs uppercase text-muted-foreground tracking-widest mb-1">{selected.station}</div>
              <h2 className="text-2xl font-bold tracking-tight">{loc(selected, "name", lang)}</h2>
              <div className="text-sm text-muted-foreground mono">{selected.yield_qty}</div>
            </div>

            <div className="mb-6">
              <div className="text-xs uppercase text-muted-foreground tracking-widest mb-2">Ingredients</div>
              <div className="grid grid-cols-2 gap-2">
                {selected.ingredients.map((ing, i) => (
                  <div key={i} className="flex justify-between px-3 py-2 rounded bg-muted/50 text-sm">
                    <span>{ing.name}</span>
                    <span className="mono font-medium">{ing.qty} {ing.unit}</span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="text-xs uppercase text-muted-foreground tracking-widest mb-2">Steps</div>
              <ol className="space-y-3">
                {(lang === "hi" && selected.steps_hi ? selected.steps_hi : selected.steps).map((s, i) => (
                  <li key={i} className="flex gap-3">
                    <div className="h-7 w-7 rounded-full bg-primary text-primary-foreground grid place-items-center mono font-bold shrink-0 text-sm">{i + 1}</div>
                    <div className="pt-1 leading-relaxed">{s}</div>
                  </li>
                ))}
              </ol>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
