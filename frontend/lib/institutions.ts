import { apiRequest } from "@/lib/api/client";

export type Institution = {
  id: number;
  name: string;
  domain: string;
  is_active: boolean;
  last_seen_at: string;
  last_synced_at: string;
  departments_synced_at: string | null;
  created_at: string;
  updated_at: string;
};

export type Department = {
  id: number;
  institution_id: number;
  external_id: number;
  name: string;
  is_active: boolean;
  last_synced_at: string;
};

type InstitutionListResponse = {
  data: Institution[];
  request_id: string;
};

type InstitutionDetailResponse = {
  data: Institution;
  request_id: string;
};

export type InstitutionSyncResponse = {
  data: {
    created: number;
    updated: number;
    activated: number;
    deactivated: number;
    synchronized_at: string;
  };
  request_id: string;
};

export type DepartmentListResponse = {
  data: {
    departments: Department[];
    refreshed: boolean;
    synchronized_at: string | null;
    expires_at: string | null;
  };
  request_id: string;
};

type IntegrationHealthResponse = {
  data: { status: "available" };
  request_id: string;
};

export function getActiveInstitutions() {
  return apiRequest<InstitutionListResponse>(
    "/admin/institutions?include_inactive=false",
  );
}

export function getInstitution(institutionId: number) {
  return apiRequest<InstitutionDetailResponse>(
    `/admin/institutions/${institutionId}`,
  );
}

export function synchronizeInstitutions() {
  return apiRequest<InstitutionSyncResponse>("/admin/institutions/sync", {
    method: "POST",
  });
}

export function getInstitutionDepartments(institutionId: number) {
  return apiRequest<DepartmentListResponse>(
    `/admin/institutions/${institutionId}/departments`,
  );
}

export function refreshInstitutionDepartments(institutionId: number) {
  return apiRequest<DepartmentListResponse>(
    `/admin/institutions/${institutionId}/departments/refresh`,
    { method: "POST" },
  );
}

export function getTvetPrimeHealth() {
  return apiRequest<IntegrationHealthResponse>(
    "/admin/integrations/tvet-prime/health",
  );
}
