import { BookOpen, Info, ShieldAlert } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/common/ui";
import {
  APP_NAME,
  BOSCH_DATASET_INFO,
  INDUSTRY_REFERENCE_CITATION,
  PROJECT_METADATA,
  PROJECT_TITLE,
} from "@/config/constants";

const LIMITATIONS = [
  "This application is a college-project monitoring prototype and does NOT control any CNC machine.",
  "There is no real PLC connectivity unless a separate backend ingestion adapter is implemented, tested, and verified on authorized hardware.",
  "Configured sensor thresholds shown by default are illustrative example values only; actual limits depend on the CNC machine make, model, and builder.",
  "Simulated and frontend-mocked telemetry is always explicitly labelled in the UI.",
  "Deep-learning predictions and evaluation metrics exist only if a real model trained on a real vibration dataset is registered and served by the FastAPI backend.",
  "Rule-based threshold alarms (air, hydraulic, lubrication, coolant, spindle temperature, ATC, tool clamp, safety door) and deep-learning vibration anomaly categories are separate systems.",
];

export function AboutPage() {
  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Info className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>{APP_NAME}</span>
          </CardTitle>
          <CardDescription>{PROJECT_TITLE}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          <p className="leading-relaxed text-muted-foreground">
            This frontend presents real-time or simulated CNC condition
            monitoring telemetry, rule-based alarm lifecycle tracking
            (Acknowledge vs. Reset), HMI-inspired status inspection, and offline
            deep-learning vibration anomaly analytics served by a separate
            FastAPI backend.
          </p>

          <dl className="grid gap-3 rounded-md border border-border bg-muted/30 p-3 sm:grid-cols-2">
            <div>
              <dt className="text-muted-foreground">Institution / Department</dt>
              <dd className="mt-0.5 font-medium text-foreground">
                {PROJECT_METADATA.institution}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Team Members</dt>
              <dd className="mt-0.5 font-medium text-foreground">
                {PROJECT_METADATA.team}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Faculty Supervisor</dt>
              <dd className="mt-0.5 font-medium text-foreground">
                {PROJECT_METADATA.supervisor}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Academic Term</dt>
              <dd className="mt-0.5 font-medium text-foreground">
                {PROJECT_METADATA.academicTerm}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Honest System Limitations</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-5 text-xs text-muted-foreground">
            {LIMITATIONS.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <Card className="border-red-500/40 bg-red-500/5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-red-700 dark:text-red-300">
            <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            <span>Safety Statement</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="text-xs text-foreground">
          Never bypass, defeat, or override safety interlocks, door switches,
          tool clamp sensors, or pressure/temperature protections. Always follow
          the CNC machine builder&apos;s official operation, electrical, and
          maintenance manuals.
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>References & Citations</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-xs text-muted-foreground">
          <p>
            <strong className="text-foreground">Industry Sensor Guide:</strong>{" "}
            {INDUSTRY_REFERENCE_CITATION}
          </p>
          <p>
            <strong className="text-foreground">Vibration Dataset:</strong>{" "}
            {BOSCH_DATASET_INFO.citation} (License: {BOSCH_DATASET_INFO.license},{" "}
            <a
              href={BOSCH_DATASET_INFO.repoUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary hover:underline"
            >
              {BOSCH_DATASET_INFO.repoUrl}
            </a>
            )
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

