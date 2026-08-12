import { apiRequest } from "@/lib/api/client";

export type ManagedAdmin = {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at?: string;
  password_changed_at?: string | null;
};

type Envelope<T> = { data: T; request_id: string };
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export function listAdminUsers(params: { search?: string; status?: "active" | "inactive" | "all"; page?: number } = {}) {
  const query = new URLSearchParams();
  if (params.search) query.set("search", params.search);
  if (params.status) query.set("status", params.status);
  if (params.page) query.set("page", String(params.page));
  const suffix = query.size ? `?${query.toString()}` : "";
  return apiRequest<Envelope<{ items: ManagedAdmin[]; total: number; page: number; page_size: number }>>(`/admin/users${suffix}`);
}

export const getAdminUser = (id: number) => apiRequest<Envelope<ManagedAdmin>>(`/admin/users/${id}`);
export const createAdminUser = (body: { full_name: string; email: string; password: string; password_confirmation: string }) => apiRequest<Envelope<ManagedAdmin>>("/admin/users", json("POST", body));
export const updateAdminUser = (id: number, body: { full_name?: string; email?: string }) => apiRequest<Envelope<ManagedAdmin>>(`/admin/users/${id}`, json("PATCH", body));
export const activateAdminUser = (id: number) => apiRequest<Envelope<ManagedAdmin>>(`/admin/users/${id}/activate`, json("POST"));
export const deactivateAdminUser = (id: number) => apiRequest<Envelope<ManagedAdmin>>(`/admin/users/${id}/deactivate`, json("POST"));
export const changeAdminPassword = (id: number, body: { current_password?: string; new_password: string; new_password_confirmation: string }) => apiRequest<Envelope<{ user_id: number; self_changed: boolean }>>(`/admin/users/${id}/change-password`, json("POST", body));
