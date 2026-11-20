"use client";

import {
  Camera,
  KeyRound,
  Loader2,
  MonitorSmartphone,
  MoreHorizontal,
  Pencil,
  Plus,
  Power,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { CopySecret } from "@/components/copy-secret";
import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { PageHeader } from "@/components/page-header";
import { PageSpinner } from "@/components/route-params";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import {
  type CvDevice,
  useCreateCvDevice,
  useCvDevices,
  useRotateCvKey,
  useUpdateCvDevice,
} from "@/features/cv/api";
import { useProjectOptions } from "@/features/projects/api";
import { errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";

export default function CvDevicesPage() {
  const router = useRouter();
  const role = useAuth((s) => s.user?.role);
  useEffect(() => {
    if (role && role !== "org_admin") router.replace("/dashboard");
  }, [role, router]);

  const { data, isLoading } = useCvDevices();
  const projects = useProjectOptions();
  const update = useUpdateCvDevice();
  const rotate = useRotateCvKey();
  const [dialog, setDialog] = useState<{ open: boolean; device?: CvDevice }>({
    open: false,
  });
  const [secret, setSecret] = useState<{ name: string; key: string } | null>(
    null,
  );
  const projectName = new Map(
    (projects.data?.items ?? []).map((p) => [p.id, p.name]),
  );

  return (
    <>
      <PageHeader
        title="CV devices"
        description="Site laptops running the CV station (attendance, safety gear, materials). Each gets its own API key."
        actions={
          <Button onClick={() => setDialog({ open: true })}>
            <Plus /> Add device
          </Button>
        }
      />
      {isLoading ? (
        <PageSpinner />
      ) : !data?.length ? (
        <EmptyState
          icon={MonitorSmartphone}
          title="No CV devices yet"
          description="Add the site laptop, copy its key into the station's .env, then open the station page on that laptop."
        />
      ) : (
        <div className="grid gap-3">
          {data.map((d) => (
            <Card key={d.id}>
              <CardContent className="grid gap-3">
                <div className="flex flex-wrap items-start gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2 font-medium">
                      {d.name}
                      {!d.is_active ? (
                        <Badge variant="outline">Revoked</Badge>
                      ) : d.online ? (
                        <Badge className="bg-emerald-600 text-white">
                          Online
                        </Badge>
                      ) : (
                        <Badge variant="destructive">Offline</Badge>
                      )}
                    </p>
                    <p className="text-muted-foreground text-xs">
                      Key cvk_{d.key_prefix}_… · last seen{" "}
                      {d.last_seen_at
                        ? formatDateTime(d.last_seen_at)
                        : "never"}
                      {d.service_version ? ` · ${d.service_version}` : ""}
                    </p>
                    <p className="text-muted-foreground text-xs">
                      Projects:{" "}
                      {d.project_ids
                        .map((p) => projectName.get(p) ?? "…")
                        .join(", ")}
                      {d.enrolled != null
                        ? ` · ${d.enrolled} faces enrolled`
                        : ""}
                      {d.outbox_pending
                        ? ` · ${d.outbox_pending} events waiting to send`
                        : ""}
                    </p>
                  </div>
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Actions for ${d.name}`}
                        />
                      }
                    >
                      <MoreHorizontal />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="w-48">
                      <DropdownMenuItem
                        onClick={() => setDialog({ open: true, device: d })}
                      >
                        <Pencil /> {t("common.edit")}
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={async () => {
                          try {
                            const res = await rotate.mutateAsync(d.id);
                            setSecret({ name: d.name, key: res.api_key });
                          } catch (err) {
                            toast.error(errorMessage(err));
                          }
                        }}
                      >
                        <KeyRound /> New API key
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={async () => {
                          try {
                            await update.mutateAsync({
                              id: d.id,
                              body: { is_active: !d.is_active },
                            });
                            toast.success(
                              d.is_active
                                ? "Device revoked"
                                : "Device re-activated",
                            );
                          } catch (err) {
                            toast.error(errorMessage(err));
                          }
                        }}
                      >
                        <Power /> {d.is_active ? "Revoke" : "Re-activate"}
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
                {d.cameras.length ? (
                  <div className="flex flex-wrap gap-2">
                    {d.cameras.map((c) => (
                      <Badge
                        key={c.camera_id}
                        variant={c.online ? "secondary" : "outline"}
                      >
                        <Camera /> {c.camera_id} · {c.role} ·{" "}
                        {c.online ? `${c.fps} fps` : "offline"}
                      </Badge>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          ))}
          <p className="text-muted-foreground text-sm">
            On the site laptop, run the station service and open{" "}
            <Link href="/station" className="underline">
              the attendance station page
            </Link>
            .
          </p>
        </div>
      )}

      <DeviceDialog
        {...dialog}
        onClose={() => setDialog({ open: false })}
        onCreated={(name, key) => setSecret({ name, key })}
      />

      <Dialog open={!!secret} onOpenChange={(o) => !o && setSecret(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>API key for {secret?.name}</DialogTitle>
            <DialogDescription>
              Put this in the station&apos;s <code>.env</code> as{" "}
              <code>IMARAH_CV_API_KEY</code>. It is shown only once.
            </DialogDescription>
          </DialogHeader>
          {secret ? <CopySecret value={secret.key} /> : null}
          <DialogFooter>
            <Button onClick={() => setSecret(null)}>Done</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function DeviceDialog({
  open,
  device,
  onClose,
  onCreated,
}: {
  open: boolean;
  device?: CvDevice;
  onClose: () => void;
  onCreated: (name: string, key: string) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{device ? "Edit device" : "Add CV device"}</DialogTitle>
          <DialogDescription>
            The station only sees workers of the projects you pick here.
          </DialogDescription>
        </DialogHeader>
        {open ? (
          <DeviceForm
            key={device?.id ?? "new"}
            device={device}
            onClose={onClose}
            onCreated={onCreated}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function DeviceForm({
  device,
  onClose,
  onCreated,
}: {
  device?: CvDevice;
  onClose: () => void;
  onCreated: (n: string, k: string) => void;
}) {
  const projects = useProjectOptions();
  const create = useCreateCvDevice();
  const update = useUpdateCvDevice();
  const [name, setName] = useState(device?.name ?? "Site laptop");
  const [picked, setPicked] = useState<string[]>(device?.project_ids ?? []);
  const pending = create.isPending || update.isPending;

  return (
    <div className="grid gap-4">
      <FormField label="Name" htmlFor="dev_name">
        <Input
          id="dev_name"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </FormField>
      <div className="grid gap-2">
        <p className="text-sm font-medium">Projects</p>
        {(projects.data?.items ?? []).map((p) => (
          <label key={p.id} className="flex items-center gap-2 text-sm">
            <Checkbox
              checked={picked.includes(p.id)}
              onCheckedChange={(c) =>
                setPicked(
                  c ? [...picked, p.id] : picked.filter((x) => x !== p.id),
                )
              }
            />
            {p.name}
          </label>
        ))}
      </div>
      <DialogFooter>
        <Button variant="outline" onClick={onClose}>
          {t("common.cancel")}
        </Button>
        <Button
          disabled={!name.trim() || picked.length === 0 || pending}
          onClick={async () => {
            try {
              if (device) {
                await update.mutateAsync({
                  id: device.id,
                  body: { name: name.trim(), project_ids: picked },
                });
                toast.success("Device updated");
              } else {
                const res = await create.mutateAsync({
                  name: name.trim(),
                  project_ids: picked,
                });
                onCreated(res.device.name, res.api_key);
              }
              onClose();
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        >
          {pending ? <Loader2 className="animate-spin" /> : null}
          {device ? t("common.save") : t("common.create")}
        </Button>
      </DialogFooter>
    </div>
  );
}
