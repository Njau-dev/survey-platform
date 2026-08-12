import { apiRequest } from "@/lib/api/client";

export type AuditEvent = {
  id: number;
  actor_admin_id: number;
  actor_name_snapshot: string;
  actor_email_snapshot: string;
  action: string;
  entity_type: string | null;
  entity_id: number | null;
  entity_label: string | null;
  details_json: Record<string, unknown> | null;
  request_id: string | null;
  created_at: string;
};

type Envelope<T> = { data: T; request_id: string };

export function listAuditLogs(params: { search?: string; action?: string; page?: number } = {}) {
  const query = new URLSearchParams();
  if (params.search) query.set("search", params.search);
  if (params.action) query.set("action", params.action);
  if (params.page) query.set("page", String(params.page));
  const suffix = query.size ? `?${query.toString()}` : "";
  return apiRequest<Envelope<{ items: AuditEvent[]; total: number; page: number; page_size: number }>>(`/admin/audit-logs${suffix}`);
}

export const getAuditLog = (id: number) => apiRequest<Envelope<AuditEvent>>(`/admin/audit-logs/${id}`);
export const clearAuditLogs = () => apiRequest<Envelope<{ event: AuditEvent }>>("/admin/audit-logs/clear", { method: "POST", body: JSON.stringify({ confirmation: "CLEAR AUDIT LOGS" }) });
