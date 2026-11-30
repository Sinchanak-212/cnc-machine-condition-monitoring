import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, RotateCcw } from "lucide-react";
import type { Alarm } from "@/api/types";
import {
  Button,
  Input,
  ModalDialog,
  Textarea,
} from "@/components/common/ui";
import { useAckAlarm } from "@/hooks/useAckAlarm";
import { useResetAlarm } from "@/hooks/useResetAlarm";

export function AcknowledgeAlarmDialog({
  alarm,
  open,
  onClose,
}: {
  alarm: Alarm | null;
  open: boolean;
  onClose: () => void;
}) {
  const [actor, setActor] = useState("operator-1");
  const [note, setNote] = useState("");
  const ackMutation = useAckAlarm();

  useEffect(() => {
    if (open) {
      setNote("");
    }
  }, [open, alarm?.alarm_id]);

  if (!alarm) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await ackMutation.mutateAsync({
        alarmId: alarm.alarm_id,
        payload: {
          actor: actor.trim() || "operator-1",
          note: note.trim() || undefined,
        },
      });
      onClose();
    } catch {
      // Error toast handled in useAckAlarm
    }
  };

  return (
    <ModalDialog
      open={open}
      onClose={onClose}
      title={`Acknowledge ${alarm.alarm_number}`}
      description="Acknowledge records that an operator has seen the alarm. It does NOT clear the fault or reset the alarm."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-md border border-border bg-muted/40 p-3 text-xs">
          <p className="font-semibold text-foreground">{alarm.description}</p>
          <p className="mt-1 font-mono text-muted-foreground">
            Measured: {alarm.measured_value ?? "--"} {alarm.unit ?? ""} |
            Threshold: {alarm.threshold_value ?? "--"} {alarm.unit ?? ""}
          </p>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="ack-actor" className="text-xs font-medium text-foreground">
            Operator / Actor ID
          </label>
          <Input
            id="ack-actor"
            value={actor}
            onChange={(e) => setActor(e.target.value)}
            required
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="ack-note" className="text-xs font-medium text-foreground">
            Acknowledgement Note (optional)
          </label>
          <Textarea
            id="ack-note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Observed condition, inspection started..."
          />
        </div>

        <p className="text-[11px] text-muted-foreground">
          Acknowledge/Reset here affect this monitoring system&apos;s alarm
          records only. They do not control a machine.
        </p>

        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose} disabled={ackMutation.isPending}>
            Cancel
          </Button>
          <Button
            type="submit"
            variant="info"
            disabled={ackMutation.isPending}
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {ackMutation.isPending ? "Acknowledging..." : "Confirm Acknowledge"}
          </Button>
        </div>
      </form>
    </ModalDialog>
  );
}

export function ResetAlarmDialog({
  alarm,
  open,
  onClose,
}: {
  alarm: Alarm | null;
  open: boolean;
  onClose: () => void;
}) {
  const [actor, setActor] = useState("operator-1");
  const [note, setNote] = useState("");
  const resetMutation = useResetAlarm();

  useEffect(() => {
    if (open) {
      setNote("");
    }
  }, [open, alarm?.alarm_id]);

  if (!alarm) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await resetMutation.mutateAsync({
        alarmId: alarm.alarm_id,
        payload: {
          actor: actor.trim() || "operator-1",
          note: note.trim() || undefined,
        },
      });
      onClose();
    } catch {
      // 409 and error toasts handled in useResetAlarm
    }
  };

  return (
    <ModalDialog
      open={open}
      onClose={onClose}
      title={`Reset Alarm Record ${alarm.alarm_number}`}
      description="Reset only after the underlying fault has been corrected."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="flex items-start gap-2.5 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
          <div>
            <p className="font-semibold">
              Reset only after the underlying fault has been corrected.
            </p>
            <p className="mt-0.5 opacity-90">
              Acknowledge/Reset here affect this monitoring system&apos;s alarm
              records only. They do not control a machine.
            </p>
          </div>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="reset-actor" className="text-xs font-medium text-foreground">
            Operator / Actor ID
          </label>
          <Input
            id="reset-actor"
            value={actor}
            onChange={(e) => setActor(e.target.value)}
            required
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="reset-note" className="text-xs font-medium text-foreground">
            Verification Note (optional)
          </label>
          <Textarea
            id="reset-note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Corrective action verified..."
          />
        </div>

        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose} disabled={resetMutation.isPending}>
            Cancel
          </Button>
          <Button
            type="submit"
            className="bg-emerald-600 text-white hover:bg-emerald-500"
            disabled={resetMutation.isPending}
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            {resetMutation.isPending ? "Resetting..." : "Confirm Reset"}
          </Button>
        </div>
      </form>
    </ModalDialog>
  );
}

