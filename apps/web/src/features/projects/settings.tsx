"use client";

import { useQuery } from "@tanstack/react-query";
import { Archive, Loader2, Pencil } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  type PpeItem,
  useArchiveProject,
  useMembers,
  usePpe,
  useProject,
  useSetMembers,
  useSetPpe,
  useUpdateProject,
} from "@/features/projects/api";
import { ProjectFormDialog } from "@/features/projects/project-form-dialog";
import { api, errorMessage, unwrap } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { t } from "@/lib/i18n";
import { PPE_ITEM, entries } from "@/lib/labels";

export function ProjectSettings({ projectId }: { projectId: string }) {
  const router = useRouter();
  const role = useAuth((s) => s.user?.role);
  const isAdmin = role === "org_admin";
  const { data: project } = useProject(projectId);
  const [editing, setEditing] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const archive = useArchiveProject();

  useEffect(() => {
    if (role && role !== "org_admin" && role !== "site_manager")
      router.replace(`/projects/${projectId}`);
  }, [role, router, projectId]);

  if (!project) return null;

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {isAdmin ? (
        <Card>
          <CardHeader>
            <CardTitle>Project details</CardTitle>
            <CardDescription>
              Name, code, client, dates, budget and site location.
            </CardDescription>
          </CardHeader>
          <CardFooter>
            <Button variant="outline" onClick={() => setEditing(true)}>
              <Pencil /> Edit details
            </Button>
          </CardFooter>
        </Card>
      ) : null}

      <PpeCard projectId={projectId} />
      {isAdmin ? (
        <CvCard projectId={projectId} enabled={project.cv_enabled} />
      ) : null}
      {isAdmin ? <MembersCard projectId={projectId} /> : null}

      {isAdmin ? (
        <Card className="ring-destructive/30">
          <CardHeader>
            <CardTitle>Archive project</CardTitle>
            <CardDescription>
              Hides the project everywhere. Its records are kept for reports and
              audit.
            </CardDescription>
          </CardHeader>
          <CardFooter>
            <Button variant="destructive" onClick={() => setArchiving(true)}>
              <Archive /> Archive project
            </Button>
          </CardFooter>
        </Card>
      ) : null}

      <ProjectFormDialog
        open={editing}
        onOpenChange={setEditing}
        project={project}
      />
      <ConfirmDialog
        open={archiving}
        onOpenChange={setArchiving}
        title={`Archive ${project.name}?`}
        description="The project will disappear from lists for everyone. This can't be undone from the app."
        confirmLabel="Archive"
        destructive
        pending={archive.isPending}
        onConfirm={async () => {
          try {
            await archive.mutateAsync(projectId);
            toast.success("Project archived");
            router.replace("/projects");
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}
      />
    </div>
  );
}

function PpeCard({ projectId }: { projectId: string }) {
  const { data } = usePpe(projectId);
  const save = useSetPpe(projectId);
  // Local edits live in `draft`; until the user changes something we show server state.
  const [draft, setDraft] = useState<PpeItem[] | null>(null);
  const items = draft ?? data?.items ?? [];
  const setItems = (fn: (prev: PpeItem[]) => PpeItem[]) => setDraft(fn(items));
  const dirty =
    data &&
    JSON.stringify([...items].sort()) !==
      JSON.stringify([...data.items].sort());

  return (
    <Card>
      <CardHeader>
        <CardTitle>Required safety gear</CardTitle>
        <CardDescription>
          The safety camera flags workers missing any of these.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-3">
        {entries(PPE_ITEM).map(([k, l]) => (
          <label key={k} className="flex items-center gap-2 text-sm">
            <Checkbox
              checked={items.includes(k)}
              onCheckedChange={(c) =>
                setItems((prev) =>
                  c ? [...prev, k] : prev.filter((x) => x !== k),
                )
              }
            />
            {l}
          </label>
        ))}
      </CardContent>
      <CardFooter>
        <Button
          disabled={!dirty || save.isPending}
          onClick={async () => {
            try {
              await save.mutateAsync(items);
              setDraft(null);
              toast.success("Safety gear requirements saved");
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        >
          {save.isPending ? <Loader2 className="animate-spin" /> : null}
          {t("common.save")}
        </Button>
      </CardFooter>
    </Card>
  );
}

function MembersCard({ projectId }: { projectId: string }) {
  const members = useMembers(projectId);
  const save = useSetMembers(projectId);
  const candidates = useQuery({
    queryKey: ["users", "member-candidates"],
    queryFn: async () => {
      const [sm, vw] = await Promise.all(
        (["site_manager", "viewer"] as const).map(async (role) =>
          unwrap(
            await api.GET("/api/v1/users", {
              params: { query: { role, page_size: 100, is_active: true } },
            }),
          ),
        ),
      );
      return [...sm.items, ...vw.items].sort((a, b) =>
        a.full_name.localeCompare(b.full_name),
      );
    },
  });
  const [draft, setDraft] = useState<string[] | null>(null);
  const selected = draft ?? members.data?.map((m) => m.user_id) ?? [];
  const setSelected = (fn: (prev: string[]) => string[]) =>
    setDraft(fn(selected));
  const dirty =
    members.data &&
    JSON.stringify([...selected].sort()) !==
      JSON.stringify(members.data.map((m) => m.user_id).sort());

  return (
    <Card>
      <CardHeader>
        <CardTitle>Team on this project</CardTitle>
        <CardDescription>
          Site managers and viewers who can open this project. Contractors get
          access through their contracts.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        {candidates.data?.length ? (
          candidates.data.map((u) => (
            <label key={u.id} className="flex items-center gap-3 text-sm">
              <Checkbox
                checked={selected.includes(u.id)}
                onCheckedChange={(c) =>
                  setSelected((prev) =>
                    c ? [...prev, u.id] : prev.filter((x) => x !== u.id),
                  )
                }
              />
              <span className="min-w-0 flex-1 truncate">
                {u.full_name}{" "}
                <span className="text-muted-foreground">· {u.email}</span>
              </span>
              <Badge variant="secondary">{t(`roles.${u.role}`)}</Badge>
            </label>
          ))
        ) : (
          <p className="text-muted-foreground text-sm">
            No site managers or viewers yet — add them under Settings → Users.
          </p>
        )}
      </CardContent>
      <CardFooter>
        <Button
          disabled={!dirty || save.isPending}
          onClick={async () => {
            try {
              await save.mutateAsync(selected);
              setDraft(null);
              toast.success("Project team updated");
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        >
          {save.isPending ? <Loader2 className="animate-spin" /> : null}
          {t("common.save")}
        </Button>
      </CardFooter>
    </Card>
  );
}

function CvCard({
  projectId,
  enabled,
}: {
  projectId: string;
  enabled: boolean;
}) {
  const update = useUpdateProject(projectId);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Face attendance</CardTitle>
        <CardDescription>
          When on, each evening workers the station never saw are marked absent
          and CV days get their final status (full / half day from hours).
          Manual entries are never overwritten.
        </CardDescription>
      </CardHeader>
      <CardFooter className="flex items-center justify-between gap-3">
        <Label htmlFor="cv_enabled">Use face attendance for this project</Label>
        <Switch
          id="cv_enabled"
          checked={enabled}
          disabled={update.isPending}
          onCheckedChange={async (v) => {
            try {
              await update.mutateAsync({ cv_enabled: v });
              toast.success(v ? "Face attendance on" : "Face attendance off");
            } catch (err) {
              toast.error(errorMessage(err));
            }
          }}
        />
      </CardFooter>
    </Card>
  );
}
