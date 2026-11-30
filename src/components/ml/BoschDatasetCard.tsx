import { ExternalLink, Layers } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/common/ui";
import { BOSCH_DATASET_INFO } from "@/config/constants";

export function BoschDatasetCard({
  showClassNote = false,
  showRawDataNote = false,
}: {
  showClassNote?: boolean;
  showRawDataNote?: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-primary" aria-hidden="true" />
          <span>{BOSCH_DATASET_INFO.name}</span>
        </CardTitle>
        <CardDescription>
          Static reference metadata (not live machine telemetry)
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-xs">
        <dl className="grid gap-2 sm:grid-cols-2">
          <div>
            <dt className="font-semibold text-foreground">Sensor</dt>
            <dd className="text-muted-foreground">{BOSCH_DATASET_INFO.sensor}</dd>
          </div>
          <div>
            <dt className="font-semibold text-foreground">Scope</dt>
            <dd className="text-muted-foreground">{BOSCH_DATASET_INFO.scope}</dd>
          </div>
          <div>
            <dt className="font-semibold text-foreground">Labels</dt>
            <dd className="text-muted-foreground">{BOSCH_DATASET_INFO.labels}</dd>
          </div>
          <div>
            <dt className="font-semibold text-foreground">License</dt>
            <dd className="text-muted-foreground">{BOSCH_DATASET_INFO.license}</dd>
          </div>
        </dl>

        <div>
          <p className="font-semibold text-foreground">Expected format</p>
          <p className="text-muted-foreground">
            {BOSCH_DATASET_INFO.expectedFormat}
          </p>
        </div>

        <div>
          <p className="font-semibold text-foreground">Citation</p>
          <p className="text-muted-foreground">{BOSCH_DATASET_INFO.citation}</p>
        </div>

        {showClassNote && (
          <p className="rounded border border-border bg-muted/40 p-2 text-muted-foreground">
            Labels come from the dataset. Class names are still read from the
            API&apos;s model metadata.
          </p>
        )}

        {showRawDataNote && (
          <p className="rounded border border-border bg-muted/40 p-2 text-muted-foreground">
            Raw data is not bundled with this app.
          </p>
        )}

        <a
          href={BOSCH_DATASET_INFO.repoUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
        >
          <span>Download from GitHub</span>
          <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
        </a>
      </CardContent>
    </Card>
  );
}

