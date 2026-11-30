import { ArrowRight, Info } from "lucide-react";
import { Card, CardContent } from "@/components/common/ui";

const CHAIN_STEPS = [
  "Sensor",
  "PLC input",
  "PLC logic / interlock",
  "HMI status / alarm",
  "Machine response",
];

export function SignalChainExplainer() {
  return (
    <Card className="border-blue-500/30 bg-blue-500/5">
      <CardContent className="space-y-2.5 p-4">
        <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-foreground">
          {CHAIN_STEPS.map((step, idx) => (
            <div key={step} className="flex items-center gap-2">
              <span className="rounded border border-border bg-card px-2.5 py-1 font-mono text-[11px]">
                {step}
              </span>
              {idx < CHAIN_STEPS.length - 1 && (
                <ArrowRight
                  className="h-3.5 w-3.5 text-muted-foreground"
                  aria-hidden="true"
                />
              )}
            </div>
          ))}
        </div>
        <div className="flex items-start gap-2 text-xs text-muted-foreground">
          <Info
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-500"
            aria-hidden="true"
          />
          <p>
            A sensor does not itself stop the machine; the PLC evaluates inputs
            and interlocks to issue machine responses and HMI alarms. This
            application is a read-only monitoring prototype and does not command
            or claim real PLC connectivity.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

