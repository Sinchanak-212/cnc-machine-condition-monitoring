import { useEffect, useState } from "react";
import { AlertTriangle, Info, ShieldAlert, Wrench } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { EmptyState, ErrorState, PanelSkeleton } from "@/components/common/States";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Select,
} from "@/components/common/ui";
import { ALARM_DEFINITIONS } from "@/config/alarms";
import { useTroubleshooting } from "@/hooks/useTroubleshooting";
import { cn } from "@/lib/utils";

export function TroubleshootingPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialCode = searchParams.get("alarm_code") || ALARM_DEFINITIONS[0].code;
  const [selectedCode, setSelectedCode] = useState(initialCode);
  const [checkedSteps, setCheckedSteps] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const paramCode = searchParams.get("alarm_code");
    if (paramCode && paramCode !== selectedCode) {
      setSelectedCode(paramCode);
    }
  }, [searchParams, selectedCode]);

  const query = useTroubleshooting(selectedCode);
  const item = query.data?.items[0];

  const handleSelectChange = (code: string) => {
    setSelectedCode(code);
    setSearchParams({ alarm_code: code });
  };

  const toggleStep = (order: number) => {
    const key = `${selectedCode}:${order}`;
    setCheckedSteps((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Wrench className="h-4 w-4 text-primary" aria-hidden="true" />
                <span>Alarm Troubleshooting Guide</span>
              </CardTitle>
              <CardDescription>
                Select one of the nine monitored rule-based alarms to view
                inspection suggestions and safety reminders
              </CardDescription>
            </div>

            <div className="w-full sm:w-80">
              <label htmlFor="ts-alarm-select" className="sr-only">
                Select alarm code
              </label>
              <Select
                id="ts-alarm-select"
                value={selectedCode}
                onChange={(e) => handleSelectChange(e.target.value)}
              >
                {ALARM_DEFINITIONS.map((def) => (
                  <option key={def.code} value={def.code}>
                    {def.alarmNumber} - {def.exactText}
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </CardHeader>
      </Card>

      {query.isLoading ? (
        <PanelSkeleton rows={5} />
      ) : query.isError ? (
        <ErrorState
          title="Failed to load troubleshooting guide"
          error={query.error}
          onRetry={() => query.refetch()}
        />
      ) : !item ? (
        <EmptyState
          title="No troubleshooting guidance returned"
          description="Select another alarm code or check the backend troubleshooting endpoint."
        />
      ) : (
        <div className="space-y-4">
          {/* Prominent Disclaimer */}
          <div
            role="note"
            className="flex items-start gap-2.5 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-200"
          >
            <AlertTriangle
              className="mt-0.5 h-4 w-4 shrink-0 text-amber-500"
              aria-hidden="true"
            />
            <div>
              <p className="font-semibold">General Guidance Disclaimer</p>
              <p className="mt-0.5">{item.disclaimer}</p>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Section 1: Inspection Suggestions (blue, info icon) */}
            <Card className="border-blue-500/40 bg-blue-500/5">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-blue-700 dark:text-blue-300">
                  <Info className="h-4 w-4" aria-hidden="true" />
                  <span>Inspection Suggestions ({item.title})</span>
                </CardTitle>
                <CardDescription>
                  Local-only checklist (checkmarks are temporary and not saved)
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ol className="space-y-2.5">
                  {item.inspection_suggestions
                    .slice()
                    .sort((a, b) => a.order - b.order)
                    .map((step) => {
                      const key = `${selectedCode}:${step.order}`;
                      const checked = Boolean(checkedSteps[key]);
                      return (
                        <li
                          key={step.order}
                          className="flex items-start gap-3 rounded-md border border-blue-500/25 bg-card/80 p-3 text-xs"
                        >
                          <input
                            type="checkbox"
                            id={`step-${step.order}`}
                            checked={checked}
                            onChange={() => toggleStep(step.order)}
                            className="mt-0.5 h-4 w-4 rounded border-border accent-blue-600"
                          />
                          <label
                            htmlFor={`step-${step.order}`}
                            className={cn(
                              "flex-1 cursor-pointer space-y-1",
                              checked && "line-through opacity-60"
                            )}
                          >
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono font-bold text-blue-600 dark:text-blue-400">
                                Step {step.order}
                              </span>
                              {step.requires_qualified_personnel && (
                                <Badge className="border-blue-500/40 bg-blue-500/10 text-blue-700 dark:text-blue-300">
                                  Qualified personnel
                                </Badge>
                              )}
                            </div>
                            <p className="text-foreground">{step.text}</p>
                          </label>
                        </li>
                      );
                    })}
                </ol>
              </CardContent>
            </Card>

            {/* Section 2: Safety Reminders (amber/red, shield icon) */}
            <Card className="border-red-500/40 bg-red-500/5">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-red-700 dark:text-red-300">
                  <ShieldAlert className="h-4 w-4" aria-hidden="true" />
                  <span>Safety Reminders</span>
                </CardTitle>
                <CardDescription>
                  Isolate energy, release stored pressure, never bypass
                  interlocks, qualified personnel only
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2.5">
                  {item.safety_reminders.map((rem, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-2.5 rounded-md border border-red-500/30 bg-card/85 p-3 text-xs text-foreground"
                    >
                      <ShieldAlert
                        className="mt-0.5 h-4 w-4 shrink-0 text-amber-500"
                        aria-hidden="true"
                      />
                      <span>{rem.text}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          </div>

          <p className="text-xs text-muted-foreground">
            Reference citation:{" "}
            <span className="font-medium text-foreground">{item.reference}</span>
          </p>
        </div>
      )}
    </div>
  );
}

