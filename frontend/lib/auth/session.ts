import { apiRequest } from "@/lib/api/client";

export type AdminUser = {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  is_superuser: boolean;
  last_login_at: string | null;
  created_at: string;
};

type AuthResponse = {
  user: AdminUser;
  token_type: string;
};

export function login(email: string, password: string) {
  return apiRequest<AuthResponse>("/admin/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function refreshSession() {
  return apiRequest<AuthResponse>("/admin/auth/refresh", { method: "POST" });
}

export function getCurrentUser() {
  return apiRequest<AdminUser>("/admin/auth/me");
}

export function logout() {
  return apiRequest<{ message: string }>("/admin/auth/logout", { method: "POST" });
}
