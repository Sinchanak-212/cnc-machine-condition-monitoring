import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MetricsAvailable } from "@/api/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/ui";

const METRIC_LABELS: Record<string, string> = {
  accuracy: "Accuracy",
  precision_macro: "Precision (macro)",
  recall_macro: "Recall (macro)",
  f1_macro: "F1-score (macro)",
};

export function EvaluationMetricsPanel({ data }: { data: MetricsAvailable }) {
  const { labels, matrix } = data.confusion_matrix;
  const maxCell = Math.max(
    1,
    ...matrix.flatMap((row) => row.map((v) => Math.abs(v)))
  );

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Object.entries(data.metrics).map(([key, value]) => (
          <Card key={key}>
            <CardContent className="p-4">
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                {METRIC_LABELS[key] ?? key}
              </p>
              <p className="mt-1 font-mono text-2xl font-bold text-foreground">
                {Number.isFinite(value) ? value.toFixed(4) : "--"}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Confusion Matrix (Evaluated on: {data.evaluated_on})</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr>
                  <th className="border border-border bg-muted/40 p-2 text-left text-muted-foreground">
                    True \ Pred
                  </th>
                  {labels.map((label) => (
                    <th
                      key={label}
                      className="border border-border bg-muted/40 p-2 font-mono text-foreground"
                    >
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {matrix.map((row, rIdx) => (
                  <tr key={labels[rIdx] ?? rIdx}>
                    <th className="border border-border bg-muted/40 p-2 text-left font-mono text-foreground">
                      {labels[rIdx] ?? rIdx}
                    </th>
                    {row.map((cell, cIdx) => {
                      const intensity = Math.min(0.85, (cell / maxCell) * 0.75 + 0.08);
                      return (
                        <td
                          key={cIdx}
                          className="border border-border p-2 text-center font-mono font-semibold text-foreground"
                          style={{
                            backgroundColor: `rgba(6, 182, 212, ${intensity})`,
                          }}
                        >
                          {cell}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Per-Class Metrics</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 pr-3">Class</th>
                  <th className="py-2 pr-3">Precision</th>
                  <th className="py-2 pr-3">Recall</th>
                  <th className="py-2 pr-3">F1</th>
                  <th className="py-2">Support</th>
                </tr>
              </thead>
              <tbody>
                {data.per_class.map((row) => (
                  <tr key={row.class_name} className="border-b border-border/60">
                    <td className="py-2 pr-3 font-mono font-medium text-foreground">
                      {row.class_name}
                    </td>
                    <td className="py-2 pr-3 font-mono">
                      {row.precision !== null && row.precision !== undefined
                        ? row.precision.toFixed(4)
                        : "--"}
                    </td>
                    <td className="py-2 pr-3 font-mono">
                      {row.recall !== null && row.recall !== undefined
                        ? row.recall.toFixed(4)
                        : "--"}
                    </td>
                    <td className="py-2 pr-3 font-mono">
                      {row.f1 !== null && row.f1 !== undefined
                        ? row.f1.toFixed(4)
                        : "--"}
                    </td>
                    <td className="py-2 font-mono">{row.support ?? "--"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>

      {data.history && data.history.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Training History (Backend Logged)</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-56 w-full" role="img" aria-label="Model training loss and accuracy curves">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.history}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="epoch" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="train_loss" stroke="#f59e0b" dot={false} />
                  <Line type="monotone" dataKey="val_loss" stroke="#ef4444" dot={false} />
                  <Line type="monotone" dataKey="train_acc" stroke="#06b6d4" dot={false} />
                  <Line type="monotone" dataKey="val_acc" stroke="#10b981" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

