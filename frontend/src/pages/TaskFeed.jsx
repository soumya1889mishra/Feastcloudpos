import { useEffect, useState } from "react";
import { api, getUser } from "@/lib/api";
import { useI18n, loc } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Check, Circle, Loader2, Zap, Camera, Clock, AlertOctagon } from "lucide-react";
import { toast } from "sonner";

const PRIORITY_STYLES = {
  high: "border-l-4 border-l-primary bg-primary/5",
  medium: "border-l-4 border-l-accent",
  low: "border-l-4 border-l-muted-foreground/30",
};

export default function TaskFeed() {
  const { t, lang } = useI18n();
  const user = getUser();
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploadingFor, setUploadingFor] = useState(null);

  const load = async () => {
    setLoading(true);
    try { const { data } = await api.get("/tasks"); setTasks(data); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const complete = async (id) => {
    await api.patch(`/tasks/${id}`, { status: "done" });
    toast.success("Task complete");
    load();
  };
  const startTask = async (id) => {
    await api.patch(`/tasks/${id}`, { status: "in_progress" });
    load();
  };

  const uploadPhoto = async (taskId, file) => {
    if (!file) return;
    setUploadingFor(taskId);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("purpose", "task_photo");
      const { data } = await api.post("/uploads", form, { headers: { "Content-Type": "multipart/form-data" } });
      await api.patch(`/tasks/${taskId}/photo`, { file_id: data.id });
      await api.patch(`/tasks/${taskId}`, { status: "done" });
      toast.success("Photo attached · Task done");
      load();
    } catch { toast.error("Upload failed"); }
    finally { setUploadingFor(null); }
  };

  const open = tasks.filter((t) => t.status !== "done");
  const done = tasks.filter((t) => t.status === "done");

  const slaBadge = (task) => {
    if (!task.due_at) return null;
    const mins = Math.floor((new Date(task.due_at).getTime() - Date.now()) / 60000);
    if (mins < 0) return { label: `${Math.abs(mins)}m overdue`, tone: "bg-destructive text-white", icon: AlertOctagon };
    if (mins < 15) return { label: `${mins}m left`, tone: "bg-primary/10 text-primary", icon: Clock };
    if (mins < 60) return { label: `${mins}m`, tone: "bg-accent/20 text-amber-800", icon: Clock };
    return { label: `${Math.floor(mins / 60)}h${mins % 60 ? " " + (mins % 60) + "m" : ""}`, tone: "bg-muted text-muted-foreground", icon: Clock };
  };

  const overdueCount = open.filter((t) => t.due_at && new Date(t.due_at).getTime() < Date.now()).length;

  return (
    <div className="space-y-6" data-testid="task-feed-page">
      <div>
        <div className="text-sm text-muted-foreground">{t("hello")}, {user?.name}</div>
        <h1 className="text-3xl font-bold tracking-tight">{t("task_feed")}</h1>
        <p className="text-muted-foreground text-sm mt-1">{t("good_shift")}</p>
      </div>

      <div className="grid grid-cols-4 gap-3">
        {[
          { label: t("open_tasks"), val: open.length, tone: "text-primary" },
          { label: t("in_progress"), val: tasks.filter((t) => t.status === "in_progress").length, tone: "text-accent" },
          { label: "Overdue", val: overdueCount, tone: overdueCount > 0 ? "text-destructive" : "text-muted-foreground" },
          { label: t("done"), val: done.length, tone: "text-emerald-600" },
        ].map((s, i) => (
          <Card key={i} className="p-4">
            <div className="text-xs text-muted-foreground uppercase tracking-wider">{s.label}</div>
            <div className={`text-3xl font-bold mono ${s.tone}`}>{s.val}</div>
          </Card>
        ))}
      </div>

      {loading ? (
        <div className="flex justify-center py-12"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>
      ) : (
        <div className="space-y-3">
          {open.length === 0 && (
            <Card className="p-8 text-center text-muted-foreground">All caught up 🎉</Card>
          )}
          {open.map((task) => (
            <Card
              key={task.id}
              data-testid={`task-card-${task.id}`}
              className={`p-4 flex items-center justify-between gap-4 ${PRIORITY_STYLES[task.priority] || ""}`}
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1 flex-wrap">
                  {task.priority === "high" && (
                    <span className="inline-flex items-center gap-1 text-[10px] uppercase font-bold text-primary bg-primary/10 px-2 py-0.5 rounded-full">
                      <Zap className="h-3 w-3" /> {t("high")}
                    </span>
                  )}
                  {task.station && (
                    <span className="text-[10px] uppercase font-mono bg-muted px-2 py-0.5 rounded-full">{task.station}</span>
                  )}
                  {task.status === "in_progress" && (
                    <span className="text-[10px] uppercase font-medium text-accent-foreground bg-accent px-2 py-0.5 rounded-full">{t("in_progress")}</span>
                  )}
                  {(() => {
                    const b = slaBadge(task);
                    if (!b) return null;
                    const Icon = b.icon;
                    return (
                      <span className={`inline-flex items-center gap-1 text-[10px] uppercase font-medium px-2 py-0.5 rounded-full ${b.tone}`}>
                        <Icon className="h-2.5 w-2.5" /> {b.label}
                      </span>
                    );
                  })()}
                </div>
                <div className="font-medium text-base leading-snug">
                  {loc(task, "title", lang)}
                </div>
                {task.note && <div className="text-sm text-muted-foreground mt-1">{task.note}</div>}
              </div>
              <div className="flex flex-col sm:flex-row gap-2 shrink-0">
                {task.status === "pending" && (
                  <Button data-testid={`task-start-${task.id}`} variant="outline" size="sm" onClick={() => startTask(task.id)} className="tactile">
                    <Circle className="h-3 w-3" /> Start
                  </Button>
                )}
                <label className="inline-flex items-center gap-1 px-3 h-9 rounded-md border border-input text-sm font-medium tactile cursor-pointer hover:bg-muted" data-testid={`task-photo-label-${task.id}`}>
                  {uploadingFor === task.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Camera className="h-3.5 w-3.5" />}
                  <input
                    type="file"
                    accept="image/*"
                    capture="environment"
                    onChange={(e) => uploadPhoto(task.id, e.target.files?.[0])}
                    className="hidden"
                    data-testid={`task-photo-input-${task.id}`}
                  />
                </label>
                <Button data-testid={`task-done-${task.id}`} size="sm" onClick={() => complete(task.id)} className="tactile">
                  <Check className="h-4 w-4" /> {t("mark_done")}
                </Button>
              </div>
            </Card>
          ))}

          {done.length > 0 && (
            <>
              <div className="text-xs uppercase tracking-widest text-muted-foreground pt-4">{t("done")} · {done.length}</div>
              {done.slice(0, 5).map((task) => (
                <div key={task.id} className="opacity-60 text-sm px-4 py-2 flex items-center gap-2">
                  <Check className="h-3 w-3 text-emerald-600" />
                  <span className="line-through">{loc(task, "title", lang)}</span>
                </div>
              ))}
            </>
          )}
        </div>
      )}
    </div>
  );
}
