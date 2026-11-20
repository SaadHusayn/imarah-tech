"use client";

import { Camera, Check, Loader2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { FormField } from "@/components/form-field";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  type Suggestion,
  useDecideSuggestion,
  useMaterialsCamera,
  useSuggestions,
} from "@/features/materials/api";
import { ApiError, errorMessage } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import { todayISO } from "@/lib/forms";
import { MATERIAL_UNIT } from "@/lib/labels";
import { cn } from "@/lib/utils";

const qty = (v: string | number | null | undefined) =>
  v === null || v === undefined
    ? "—"
    : new Intl.NumberFormat("en-PK", { maximumFractionDigits: 3 }).format(
        Number(v),
      );

const ZONE_TONE: Record<string, string> = {
  present: "bg-emerald-600 text-white",
  used: "bg-red-600 text-white",
  empty: "bg-muted text-foreground",
};

/** Materials camera on Project → Materials (D-062): suggestions to confirm + camera vs ledger. OA/SM only. */
export function CameraPanel({ projectId }: { projectId: string }) {
  const view = useMaterialsCamera(projectId);
  const pending = useSuggestions(projectId, "pending");
  const [confirming, setConfirming] = useState<Suggestion | null>(null);
  const decide = useDecideSuggestion(projectId);

  const v = view.data;
  const items = pending.data?.items ?? [];
  if (!v || (!v.cameras.length && !items.length)) {
    return (
      <p className="text-muted-foreground flex items-center gap-2 text-sm">
        <Camera className="size-4" /> No materials camera yet. On the site
        laptop open <code>/station/materials</code> and draw a zone around the
        storage area.
      </p>
    );
  }

  return (
    <section
      className="grid gap-3 rounded-xl border p-4"
      aria-labelledby="cam-title"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h2 id="cam-title" className="flex items-center gap-2 font-semibold">
          <Camera className="size-4" /> Materials camera
        </h2>
        {v.observed_at ? (
          <span className="text-muted-foreground text-xs">
            last seen {formatDateTime(v.observed_at)}
          </span>
        ) : null}
        {items.length ? (
          <Badge variant="destructive">{items.length} to confirm</Badge>
        ) : null}
      </div>

      {items.length ? (
        <ul className="grid gap-2">
          {items.map((s) => (
            <li
              key={s.id}
              className="flex flex-wrap items-center gap-3 rounded-lg border p-2"
            >
              {s.snapshot_url ? (
                <a
                  href={s.snapshot_url}
                  target="_blank"
                  rel="noreferrer"
                  className="shrink-0"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element -- presigned storage URL */}
                  <img
                    src={s.snapshot_url}
                    alt="Camera snapshot"
                    className="h-14 w-20 rounded object-cover"
                  />
                </a>
              ) : null}
              <div className="min-w-0 flex-1">
                <p className="font-medium">
                  {s.material_name}:{" "}
                  {s.kind === "items"
                    ? `${s.items_count} × ${s.label} gone`
                    : `${s.zone_name ?? s.zone_key} emptied`}
                </p>
                <p className="text-muted-foreground text-xs">
                  {formatDateTime(s.observed_at)} · camera {s.camera_id}
                  {s.suggested_qty
                    ? ` · suggests ${qty(s.suggested_qty)} ${MATERIAL_UNIT[s.unit]}`
                    : " · enter the quantity"}
                </p>
              </div>
              <div className="flex gap-2">
                <Button size="sm" onClick={() => setConfirming(s)}>
                  <Check /> Confirm
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={decide.isPending}
                  onClick={async () => {
                    try {
                      await decide.mutateAsync({ id: s.id });
                      toast.success("Dismissed");
                    } catch (err) {
                      toast.error(errorMessage(err));
                    }
                  }}
                >
                  <X /> Dismiss
                </Button>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground text-sm">Nothing to confirm.</p>
      )}

      <div className="grid gap-4 md:grid-cols-[1fr_auto]">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">
              Camera count next to the ledger balance
            </caption>
            <thead className="text-muted-foreground text-left text-xs">
              <tr>
                <th className="py-1 font-normal">Camera sees</th>
                <th className="py-1 font-normal">Material</th>
                <th className="py-1 text-right font-normal">On camera</th>
                <th className="py-1 text-right font-normal">Ledger</th>
              </tr>
            </thead>
            <tbody>
              {v.rows.map((r) => (
                <tr key={r.label} className="border-t">
                  <td className="py-1">{r.label}</td>
                  <td className="py-1">
                    {r.material_name ?? (
                      <span className="text-muted-foreground">
                        not linked — set a camera label
                      </span>
                    )}
                  </td>
                  <td className="py-1 text-right tabular-nums">
                    {r.camera_present}
                    {r.camera_used ? (
                      <span className="text-muted-foreground">
                        {" "}
                        (+{r.camera_used} used)
                      </span>
                    ) : null}
                  </td>
                  <td className="py-1 text-right tabular-nums">
                    {r.ledger_balance != null
                      ? `${qty(r.ledger_balance)} ${r.unit ? MATERIAL_UNIT[r.unit] : ""}`
                      : "—"}
                  </td>
                </tr>
              ))}
              {!v.rows.length ? (
                <tr>
                  <td colSpan={4} className="text-muted-foreground py-1">
                    Nothing counted in the last report.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
          {v.zones.length ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {v.zones.map((z) => (
                <span
                  key={`${z.camera_id}-${z.zone_key}`}
                  className={cn(
                    "rounded-md px-2 py-1 text-xs",
                    ZONE_TONE[z.status ?? "empty"] ?? ZONE_TONE.empty,
                  )}
                  title={
                    z.status_at
                      ? `as of ${formatDateTime(z.status_at)}`
                      : undefined
                  }
                >
                  {z.zone_key} {z.name}
                  {z.material_name ? ` (${z.material_name})` : ""}:{" "}
                  {z.status ?? "no report yet"}
                </span>
              ))}
            </div>
          ) : null}
          <p className="text-muted-foreground mt-2 text-xs">
            The camera counts what it can see; the ledger also holds stock
            stored elsewhere. Camera numbers never change the ledger until you
            confirm.
          </p>
        </div>
        {v.snapshot_url ? (
          <a href={v.snapshot_url} target="_blank" rel="noreferrer">
            {/* eslint-disable-next-line @next/next/no-img-element -- presigned storage URL */}
            <img
              src={v.snapshot_url}
              alt="Latest materials camera view"
              className="max-h-44 rounded-lg border object-contain"
            />
          </a>
        ) : null}
      </div>

      <ConfirmDialog
        suggestion={confirming}
        onClose={() => setConfirming(null)}
        projectId={projectId}
      />
    </section>
  );
}

function ConfirmDialog({
  suggestion,
  onClose,
  projectId,
}: {
  suggestion: Suggestion | null;
  onClose: () => void;
  projectId: string;
}) {
  return (
    <Dialog open={!!suggestion} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        {suggestion ? (
          <ConfirmForm
            key={suggestion.id}
            s={suggestion}
            projectId={projectId}
            onDone={onClose}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function ConfirmForm({
  s,
  projectId,
  onDone,
}: {
  s: Suggestion;
  projectId: string;
  onDone: () => void;
}) {
  const decide = useDecideSuggestion(projectId);
  const [quantity, setQuantity] = useState(
    s.suggested_qty ? String(Number(s.suggested_qty)) : "",
  );
  const [date, setDate] = useState(todayISO());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="grid gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        try {
          await decide.mutateAsync({
            id: s.id,
            confirm: {
              quantity,
              txn_date: date,
              note: note.trim() || undefined,
            },
          });
          toast.success("Consumption recorded");
          onDone();
        } catch (err) {
          setError(err instanceof ApiError ? err.message : errorMessage(err));
        }
      }}
    >
      <DialogHeader>
        <DialogTitle>Confirm consumption — {s.material_name}</DialogTitle>
        <DialogDescription>
          Records a normal “used” movement in the ledger. Change the quantity if
          the camera got it wrong.
        </DialogDescription>
      </DialogHeader>
      <FormField label={`Quantity (${MATERIAL_UNIT[s.unit]})`} htmlFor="sg_qty">
        <Input
          id="sg_qty"
          inputMode="decimal"
          required
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          autoFocus
        />
      </FormField>
      <FormField label="Date" htmlFor="sg_date">
        <Input
          id="sg_date"
          type="date"
          required
          max={todayISO()}
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
      </FormField>
      <FormField
        label="Note"
        htmlFor="sg_note"
        hint="Blank = “From materials camera …”"
      >
        <Input
          id="sg_note"
          maxLength={500}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </FormField>
      {error ? (
        <p className="text-destructive text-sm" role="alert">
          {error}
        </p>
      ) : null}
      <DialogFooter>
        <Button type="submit" disabled={decide.isPending || !quantity}>
          {decide.isPending ? <Loader2 className="animate-spin" /> : <Check />}{" "}
          Record consumption
        </Button>
      </DialogFooter>
    </form>
  );
}
