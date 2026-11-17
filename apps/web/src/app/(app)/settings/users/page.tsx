"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { KeyRound, Loader2, MoreHorizontal, Pencil, Plus, Search, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { CopySecret } from "@/components/copy-secret";
import { type Column, DataTable } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { FormField } from "@/components/form-field";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  type AssignableRole,
  type User,
  useCreateUser,
  useResetPassword,
  useUpdateUser,
  useUsers,
} from "@/features/users/api";
import { ApiError, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";

const ASSIGNABLE: AssignableRole[] = ["org_admin", "site_manager", "viewer"];

const createSchema = z.object({
  full_name: z.string().trim().min(1, "Required").max(200),
  email: z.email("Enter a valid email"),
  phone: z.string().trim().max(30).optional(),
  role: z.enum(["org_admin", "site_manager", "viewer"]),
});
type CreateValues = z.infer<typeof createSchema>;

const editSchema = z.object({
  full_name: z.string().trim().min(1, "Required").max(200),
  phone: z.string().trim().max(30).optional(),
  role: z.enum(["org_admin", "site_manager", "viewer"]).optional(),
  is_active: z.boolean(),
});
type EditValues = z.infer<typeof editSchema>;

export default function UsersPage() {
  const router = useRouter();
  const me = useAuth((s) => s.user)!;
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [role, setRole] = useState<User["role"] | "">("");
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<User | null>(null);
  const [secret, setSecret] = useState<{ title: string; email: string; password: string } | null>(null);

  // Admin-only screen (server enforces too).
  useEffect(() => {
    if (me.role !== "org_admin") router.replace("/dashboard");
  }, [me.role, router]);

  useEffect(() => {
    const id = setTimeout(() => {
      setSearch(q);
      setPage(1);
    }, 300);
    return () => clearTimeout(id);
  }, [q]);

  const { data, isLoading } = useUsers({ page, q: search, role: role || undefined });
  const reset = useResetPassword();

  const columns: Column<User>[] = [
    {
      key: "name",
      header: "Name",
      cell: (u) => (
        <div className="min-w-0">
          <p className="truncate font-medium">
            {u.full_name}
            {u.id === me.id ? <span className="text-muted-foreground font-normal"> (you)</span> : null}
          </p>
          <p className="text-muted-foreground truncate text-xs">{u.email}</p>
        </div>
      ),
    },
    { key: "role", header: "Role", cell: (u) => <Badge variant="secondary">{t(`roles.${u.role}`)}</Badge> },
    {
      key: "status",
      header: "Status",
      hideOnMobile: true,
      cell: (u) =>
        !u.is_active ? (
          <Badge variant="outline">{t("common.inactive")}</Badge>
        ) : u.must_change_password ? (
          <Badge variant="outline">Pending first login</Badge>
        ) : (
          <Badge>{t("common.active")}</Badge>
        ),
    },
    {
      key: "last_login",
      header: "Last sign-in",
      hideOnMobile: true,
      cell: (u) => <span className="text-muted-foreground text-sm">{formatDateTime(u.last_login_at, me.organization?.timezone)}</span>,
    },
    {
      key: "actions",
      header: <span className="sr-only">{t("common.actions")}</span>,
      className: "w-10 text-right",
      cell: (u) => (
        <DropdownMenu>
          <DropdownMenuTrigger render={<Button variant="ghost" size="icon" aria-label={`Actions for ${u.full_name}`} />}>
            <MoreHorizontal />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48">
            <DropdownMenuItem onClick={() => setEditing(u)}>
              <Pencil /> {t("common.edit")}
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={reset.isPending}
              onClick={async () => {
                try {
                  const res = await reset.mutateAsync(u.id);
                  setSecret({ title: "Password reset", email: u.email, password: res.temp_password });
                } catch (err) {
                  toast.error(errorMessage(err));
                }
              }}
            >
              <KeyRound /> Reset password
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="Users"
        description="People in your organization and what they can do."
        actions={
          <Button onClick={() => setCreating(true)}>
            <Plus /> Add user
          </Button>
        }
      />

      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2" />
          <Input placeholder="Search name or email" className="pl-8" value={q} onChange={(e) => setQ(e.target.value)} aria-label={t("common.search")} />
        </div>
        <NativeSelect
          className="sm:w-48"
          value={role}
          aria-label="Filter by role"
          onChange={(e) => {
            setRole(e.target.value as User["role"] | "");
            setPage(1);
          }}
        >
          <option value="">All roles</option>
          {(["org_admin", "site_manager", "contractor", "viewer"] as const).map((r) => (
            <option key={r} value={r}>
              {t(`roles.${r}`)}
            </option>
          ))}
        </NativeSelect>
      </div>

      <DataTable
        columns={columns}
        rows={data?.items}
        rowKey={(u) => u.id}
        loading={isLoading}
        page={page}
        pageSize={data?.page_size ?? 25}
        total={data?.total ?? 0}
        onPageChange={setPage}
        empty={
          <EmptyState
            icon={UserPlus}
            title="No users match"
            description={search || role ? "Try a different search or filter." : "Add your first team member."}
          />
        }
      />

      <CreateUserDialog
        open={creating}
        onOpenChange={setCreating}
        onCreated={(email, password) => setSecret({ title: "User created", email, password })}
      />
      <EditUserDialog user={editing} isSelf={editing?.id === me.id} onClose={() => setEditing(null)} />

      <Dialog open={!!secret} onOpenChange={(o) => !o && setSecret(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{secret?.title}</DialogTitle>
            <DialogDescription>
              Share this temporary password with <strong>{secret?.email}</strong> in person or by message. It
              is shown only once; they must change it at first sign-in.
            </DialogDescription>
          </DialogHeader>
          {secret ? <CopySecret value={secret.password} /> : null}
          <DialogFooter>
            <Button onClick={() => setSecret(null)}>Done</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function CreateUserDialog({
  open,
  onOpenChange,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onCreated: (email: string, password: string) => void;
}) {
  const create = useCreateUser();
  const form = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: { full_name: "", email: "", phone: "", role: "site_manager" },
  });

  useEffect(() => {
    if (open) form.reset({ full_name: "", email: "", phone: "", role: "site_manager" });
  }, [open, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      const res = await create.mutateAsync({ ...v, phone: v.phone || null });
      onOpenChange(false);
      onCreated(res.user.email, res.temp_password);
    } catch (err) {
      if (err instanceof ApiError && err.code === "EMAIL_TAKEN") {
        form.setError("email", { message: err.message });
        return;
      }
      toast.error(errorMessage(err));
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add user</DialogTitle>
          <DialogDescription>
            They&apos;ll get a temporary password. Contractor logins are created from the contractor&apos;s page.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid gap-4" noValidate>
          <FormField label={t("auth.fullName")} htmlFor="new_full_name" error={errors.full_name?.message}>
            <Input id="new_full_name" aria-invalid={!!errors.full_name} {...form.register("full_name")} />
          </FormField>
          <FormField label={t("auth.email")} htmlFor="new_email" error={errors.email?.message}>
            <Input id="new_email" type="email" aria-invalid={!!errors.email} {...form.register("email")} />
          </FormField>
          <FormField label="Phone (optional)" htmlFor="new_phone" error={errors.phone?.message}>
            <Input id="new_phone" type="tel" {...form.register("phone")} />
          </FormField>
          <FormField label="Role" htmlFor="new_role">
            <NativeSelect id="new_role" {...form.register("role")}>
              {ASSIGNABLE.map((r) => (
                <option key={r} value={r}>
                  {t(`roles.${r}`)}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={create.isPending}>
              {create.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.create")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function EditUserDialog({ user, isSelf, onClose }: { user: User | null; isSelf: boolean; onClose: () => void }) {
  const update = useUpdateUser();
  const form = useForm<EditValues>({ resolver: zodResolver(editSchema) });
  const isContractor = user?.role === "contractor";

  useEffect(() => {
    if (user)
      form.reset({
        full_name: user.full_name,
        phone: user.phone ?? "",
        role: isContractor ? undefined : (user.role as AssignableRole),
        is_active: user.is_active,
      });
  }, [user, form, isContractor]);

  const onSubmit = form.handleSubmit(async (v) => {
    if (!user) return;
    try {
      await update.mutateAsync({
        id: user.id,
        body: {
          full_name: v.full_name,
          phone: v.phone || null,
          ...(isContractor || isSelf ? {} : { role: v.role }),
          ...(isSelf ? {} : { is_active: v.is_active }),
        },
      });
      toast.success("User updated");
      onClose();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  });
  const { errors } = form.formState;

  return (
    <Dialog open={!!user} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit user</DialogTitle>
          <DialogDescription>{user?.email}</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="grid gap-4" noValidate>
          <FormField label={t("auth.fullName")} htmlFor="edit_full_name" error={errors.full_name?.message}>
            <Input id="edit_full_name" {...form.register("full_name")} />
          </FormField>
          <FormField label="Phone" htmlFor="edit_phone">
            <Input id="edit_phone" type="tel" {...form.register("phone")} />
          </FormField>
          {!isContractor ? (
            <FormField label="Role" htmlFor="edit_role" hint={isSelf ? "You can't change your own role." : undefined}>
              <NativeSelect id="edit_role" disabled={isSelf} {...form.register("role")}>
                {ASSIGNABLE.map((r) => (
                  <option key={r} value={r}>
                    {t(`roles.${r}`)}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          ) : null}
          <div className="flex items-center justify-between gap-4 rounded-lg border p-3">
            <div>
              <Label htmlFor="edit_active">Active</Label>
              <p className="text-muted-foreground text-xs">Inactive users can&apos;t sign in.</p>
            </div>
            <Controller
              control={form.control}
              name="is_active"
              render={({ field }) => (
                <Switch id="edit_active" disabled={isSelf} checked={field.value} onCheckedChange={field.onChange} />
              )}
            />
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={update.isPending}>
              {update.isPending ? <Loader2 className="animate-spin" /> : null}
              {t("common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
