import { useRef, useState } from "react";
import { Mic, Square, Loader2, Sparkles, X } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { api } from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";

export default function VoiceFab({ onAction }) {
  const { t, lang } = useI18n();
  const [state, setState] = useState("idle"); // idle | listening | transcribing | thinking | result
  const [result, setResult] = useState(null);
  const mediaRef = useRef(null);
  const chunksRef = useRef([]);

  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream, { mimeType: "audio/webm" });
      chunksRef.current = [];
      mr.ondataavailable = (e) => e.data.size && chunksRef.current.push(e.data);
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setState("transcribing");
        try {
          const form = new FormData();
          form.append("audio", blob, "note.webm");
          form.append("language", lang);
          const { data: tr } = await api.post("/voice/transcribe", form, {
            headers: { "Content-Type": "multipart/form-data" },
          });
          setState("thinking");
          const { data: parsed } = await api.post("/voice/parse", { text: tr.text });
          setResult(parsed);
          setState("result");
        } catch (err) {
          console.error(err);
          toast.error("Voice failed");
          setState("idle");
        }
      };
      mr.start();
      mediaRef.current = mr;
      setState("listening");
    } catch (e) {
      toast.error("Microphone permission denied");
    }
  };

  const stop = () => {
    if (mediaRef.current && mediaRef.current.state !== "inactive") {
      mediaRef.current.stop();
    }
  };

  const saveAsTask = async () => {
    if (!result) return;
    try {
      const { data } = await api.post("/voice/execute", { action: result.action, transcript: result.transcript });
      const routed = data.routed_to;
      const messages = {
        wastage: "Logged as wastage ✓",
        grn: "Logged as GRN + inventory updated ✓",
        inventory: "Stock updated ✓",
        menu: "Item marked 86 (unavailable) ✓",
        task_complete: "Existing task marked done ✓",
        task: "Saved to task feed ✓",
      };
      toast.success(messages[routed] || `Routed to ${routed}`);
      if (onAction) onAction(result);
      setState("idle");
      setResult(null);
    } catch {
      toast.error("Could not save");
    }
  };

  const label = state === "listening" ? t("listening")
    : state === "transcribing" ? t("transcribing")
    : state === "thinking" ? t("thinking")
    : t("tap_to_speak");

  return (
    <>
      <div className="fixed bottom-6 right-6 z-40 flex flex-col items-end gap-2">
        <div className="text-xs bg-background/80 backdrop-blur px-3 py-1 rounded-full border border-border shadow">
          {label}
        </div>
        {state === "listening" ? (
          <Button
            data-testid="voice-stop-btn"
            onClick={stop}
            className="h-16 w-16 rounded-full bg-primary hover:bg-primary/90 shadow-xl mic-pulse tactile"
          >
            <Square className="h-6 w-6" fill="currentColor" />
          </Button>
        ) : state === "idle" ? (
          <Button
            data-testid="voice-start-btn"
            onClick={start}
            className="h-16 w-16 rounded-full bg-primary hover:bg-primary/90 shadow-xl tactile"
          >
            <Mic className="h-6 w-6" />
          </Button>
        ) : (
          <Button disabled className="h-16 w-16 rounded-full bg-primary/70 shadow-xl">
            <Loader2 className="h-6 w-6 animate-spin" />
          </Button>
        )}
      </div>

      {state === "result" && result && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-4" onClick={() => setState("idle")}>
          <div className="bg-card w-full max-w-md rounded-2xl border border-border shadow-2xl p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className="h-8 w-8 rounded-full bg-primary/10 flex items-center justify-center">
                  <Sparkles className="h-4 w-4 text-primary" />
                </div>
                <div className="font-semibold">{t("voice_captured")}</div>
              </div>
              <button data-testid="voice-close-btn" onClick={() => { setState("idle"); setResult(null); }}>
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="text-xs uppercase text-muted-foreground mb-1">Transcript</div>
            <div className="text-sm mb-3 italic">&ldquo;{result.transcript}&rdquo;</div>
            <div className="text-xs uppercase text-muted-foreground mb-1">AI Action</div>
            <div className="bg-muted rounded-lg p-3 mb-4">
              <div className="text-xs font-mono uppercase text-primary mb-1">{result.action?.action_type}</div>
              <div className="text-sm font-medium">{result.action?.summary}</div>
              {result.action?.item && (
                <div className="text-xs mt-1 text-muted-foreground">
                  {result.action.item} · <span className="font-mono">{result.action.quantity} {result.action.unit || ""}</span>
                </div>
              )}
            </div>
            <Button data-testid="voice-save-task-btn" onClick={saveAsTask} className="w-full">
              Route to {result.action?.action_type || "task"} →
            </Button>
          </div>
        </div>
      )}
    </>
  );
}
