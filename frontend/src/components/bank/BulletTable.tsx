import { useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Pencil, Trash2 } from "lucide-react";
import { useDeleteBullet, useBulkDelete } from "@/hooks/useBulletBank";
import BulletForm from "./BulletForm";
import RoleEditModal from "./RoleEditModal";
import CompanyEditModal from "./CompanyEditModal";
import ConfirmationModal from "@/components/common/ConfirmationModal";
import type { BulletBankEntry } from "@/types";
import {
  groupCompanyRowsIntoRoles,
  groupConsecutiveCompanies,
  normalizeCompany,
  sortBulletsForDisplay,
} from "@/utils/bulletBankDisplay";

interface Props {
  bullets: BulletBankEntry[];
  editingId: string | null;
  onEdit: (id: string) => void;
  onEditDone: () => void;
}

export default function BulletTable({
  bullets,
  editingId,
  onEdit,
  onEditDone,
}: Props) {
  const deleteBullet = useDeleteBullet();
  const bulkDelete = useBulkDelete();
  /** `true` = expanded. Missing key = collapsed (saves vertical space). */
  const [openCompanies, setOpenCompanies] = useState<Record<string, boolean>>({});
  /** Role being edited: roleKey for the role. */
  const [editingRoleKey, setEditingRoleKey] = useState<string | null>(null);
  /** Role pending delete confirmation. */
  const [deleteRolePending, setDeleteRolePending] = useState<{
    companyNorm: string;
    roleKey: string;
    roleLabel: string;
    bulletIds: string[];
  } | null>(null);
  /** Company pending delete confirmation. */
  const [deleteCompanyPending, setDeleteCompanyPending] = useState<{
    companyName: string;
    bulletIds: string[];
  } | null>(null);
  /** Company being renamed. */
  const [editingCompany, setEditingCompany] = useState<string | null>(null);

  const sorted = useMemo(() => sortBulletsForDisplay(bullets), [bullets]);
  const companyGroups = useMemo(
    () => groupConsecutiveCompanies(sorted),
    [sorted]
  );

  useEffect(() => {
    if (!editingId) return;
    const entry = sorted.find((b) => b.bullet_id === editingId);
    if (!entry) return;
    const norm = normalizeCompany(entry.company);
    setOpenCompanies((prev) => ({ ...prev, [norm]: true }));
  }, [editingId, sorted]);

  const toggleCompany = (norm: string) => {
    setOpenCompanies((prev) => ({
      ...prev,
      [norm]: !prev[norm],
    }));
  };

  return (
    <div className="bg-surface-container-lowest rounded-2xl border border-outline-variant/10 overflow-hidden">
      <div className="px-4 py-2.5 bg-surface-container-low border-b border-outline-variant/10 flex flex-wrap items-center justify-between gap-2">
        <p className="text-[10px] font-bold text-outline uppercase tracking-wider">
          By employer
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              const next: Record<string, boolean> = {};
              for (const g of companyGroups) {
                next[normalizeCompany(g.displayCompany)] = true;
              }
              setOpenCompanies(next);
            }}
            className="text-[11px] font-medium text-primary hover:underline"
          >
            Expand all
          </button>
          <span className="text-outline text-[11px]">·</span>
          <button
            type="button"
            onClick={() => setOpenCompanies({})}
            className="text-[11px] font-medium text-primary hover:underline"
          >
            Collapse all
          </button>
        </div>
      </div>

      <div className="divide-y divide-outline-variant/10">
        {companyGroups.map((company) => {
          const norm = normalizeCompany(company.displayCompany);
          const expanded = openCompanies[norm] === true;
          const roleGroups = groupCompanyRowsIntoRoles(company.rows);
          const nRoles = roleGroups.length;
          const nBullets = company.rows.length;

          return (
            <section key={norm} aria-label={company.displayCompany}>
              <div className="flex items-start gap-3 px-4 py-3.5 group">
                <button
                  type="button"
                  onClick={() => toggleCompany(norm)}
                  aria-expanded={expanded}
                  className="flex-1 flex items-start gap-3 text-left hover:bg-primary/5 transition-colors rounded-lg -m-1 p-1"
                >
                  <span className="mt-0.5 text-outline shrink-0" aria-hidden>
                    {expanded ? (
                      <ChevronDown className="w-5 h-5" />
                    ) : (
                      <ChevronRight className="w-5 h-5" />
                    )}
                  </span>
                  <div className="w-9 h-9 shrink-0 rounded-xl bg-surface-container-low flex items-center justify-center text-xs font-bold text-outline">
                    {company.displayCompany.charAt(0).toUpperCase()}
                  </div>
                  <div className="min-w-0 flex-1">
                    <span className="font-semibold text-on-surface block leading-snug">
                      {company.displayCompany}
                    </span>
                    <span className="text-xs text-on-surface-variant mt-0.5 block">
                      {nBullets} {nBullets === 1 ? "bullet" : "bullets"}
                      {" · "}
                      {nRoles} {nRoles === 1 ? "role" : "roles"}
                    </span>
                  </div>
                </button>
                {expanded && (
                  <div className="flex gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditingCompany(norm);
                      }}
                      className="p-1.5 hover:bg-surface-container-low rounded-lg text-outline hover:text-on-surface"
                      aria-label="Edit company name"
                      title="Rename company"
                    >
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeleteCompanyPending({
                          companyName: company.displayCompany,
                          bulletIds: company.rows.map((r) => r.bullet_id),
                        });
                      }}
                      className="p-1.5 hover:bg-error-container rounded-lg text-outline hover:text-error"
                      aria-label="Delete company"
                      title="Delete all bullets for this company"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )}
              </div>
              {editingCompany === norm && (
                <CompanyEditModal
                  companyName={company.displayCompany}
                  bulletIds={company.rows.map((r) => r.bullet_id)}
                  onSuccess={() => setEditingCompany(null)}
                  onCancel={() => setEditingCompany(null)}
                />
              )}

              {expanded && (
                <div className="px-3 pb-4 pt-0 border-t border-outline-variant/5 bg-surface-container-lowest/60">
                  {roleGroups.map((role) => (
                    <div
                      key={role.roleKey}
                      className="mt-4 first:mt-3 border-l-2 border-primary/35 pl-3 ml-2"
                    >
                      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 pb-2">
                        <h3 className="text-sm font-semibold text-on-surface">
                          {role.jobTitle}
                          {role.product && (
                            <span className="font-normal text-on-surface-variant"> &ndash; {role.product}</span>
                          )}
                        </h3>
                        <span className="text-xs text-outline tabular-nums">
                          {role.dateRangeLabel}
                        </span>
                        {(role.city || role.country) && (
                          <span className="text-xs text-outline">
                            {[role.city, role.country].filter(Boolean).join(", ")}
                          </span>
                        )}
                        <span className="text-[10px] uppercase tracking-wide text-outline font-bold">
                          {role.rows.length}{" "}
                          {role.rows.length === 1 ? "bullet" : "bullets"}
                        </span>
                        <div className="flex gap-0.5 ml-auto">
                          <button
                            type="button"
                            onClick={() => setEditingRoleKey(role.roleKey)}
                            className="p-1.5 hover:bg-surface-container-low rounded-lg text-outline hover:text-on-surface"
                            aria-label="Edit role"
                            title="Edit position, city, country, product"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setDeleteRolePending({
                                companyNorm: norm,
                                roleKey: role.roleKey,
                                roleLabel: `${role.jobTitle}${role.product ? ` – ${role.product}` : ""}`,
                                bulletIds: role.rows.map((r) => r.bullet_id),
                              })
                            }
                            className="p-1.5 hover:bg-error-container rounded-lg text-outline hover:text-error"
                            aria-label="Delete role"
                            title="Delete this role and all its bullets"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                      {editingRoleKey === role.roleKey && (
                        <RoleEditModal
                          role={role}
                          bulletIds={role.rows.map((r) => r.bullet_id)}
                          onSuccess={() => setEditingRoleKey(null)}
                          onCancel={() => setEditingRoleKey(null)}
                        />
                      )}

                      <ul className="space-y-2 list-none m-0 p-0">
                        {role.rows.map((b) => (
                          <li key={b.bullet_id}>
                            {editingId === b.bullet_id ? (
                              <div className="rounded-xl border border-outline-variant/20 bg-surface-container-low/50 p-4">
                                <BulletForm
                                  initial={b}
                                  onSuccess={onEditDone}
                                  onCancel={onEditDone}
                                />
                              </div>
                            ) : (
                              <div className="flex flex-col sm:flex-row sm:items-start gap-3 rounded-xl bg-surface-container-low/40 border border-outline-variant/10 px-3 py-2.5 hover:border-outline-variant/25 transition-colors">
                                <p className="text-sm text-on-surface flex-1 min-w-0 break-words leading-relaxed">
                                  {b.bullet_text}
                                </p>
                                <div className="flex items-center gap-2 shrink-0 sm:flex-col sm:items-end sm:gap-1">
                                  {b.early_career && (
                                    <span className="px-2 py-0.5 bg-secondary-container text-secondary text-[10px] font-bold rounded whitespace-nowrap">
                                      Early
                                    </span>
                                  )}
                                  <div className="flex gap-0.5">
                                    <button
                                      type="button"
                                      onClick={() => onEdit(b.bullet_id)}
                                      className="p-2 hover:bg-surface-container-low rounded-lg"
                                      aria-label="Edit bullet"
                                    >
                                      <Pencil className="w-4 h-4" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() =>
                                        deleteBullet.mutate(b.bullet_id)
                                      }
                                      className="p-2 hover:bg-error-container rounded-lg text-error"
                                      aria-label="Delete bullet"
                                    >
                                      <Trash2 className="w-4 h-4" />
                                    </button>
                                  </div>
                                </div>
                              </div>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </section>
          );
        })}
      </div>

      {deleteRolePending && (
        <ConfirmationModal
          title="Delete role"
          message={`Delete this role (${deleteRolePending.roleLabel}) and all ${deleteRolePending.bulletIds.length} bullet${deleteRolePending.bulletIds.length !== 1 ? "s" : ""}? This cannot be undone.`}
          confirmLabel="Delete"
          destructive
          onConfirm={async () => {
            await bulkDelete.mutateAsync(deleteRolePending.bulletIds);
            setDeleteRolePending(null);
          }}
          onCancel={() => setDeleteRolePending(null)}
          isLoading={bulkDelete.isPending}
        />
      )}
      {deleteCompanyPending && (
        <ConfirmationModal
          title="Delete company"
          message={`Delete all ${deleteCompanyPending.bulletIds.length} bullet${deleteCompanyPending.bulletIds.length !== 1 ? "s" : ""} for ${deleteCompanyPending.companyName}? This cannot be undone.`}
          confirmLabel="Delete"
          destructive
          onConfirm={async () => {
            await bulkDelete.mutateAsync(deleteCompanyPending.bulletIds);
            setDeleteCompanyPending(null);
          }}
          onCancel={() => setDeleteCompanyPending(null)}
          isLoading={bulkDelete.isPending}
        />
      )}
    </div>
  );
}
