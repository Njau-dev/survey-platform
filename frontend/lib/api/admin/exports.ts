import { apiUrl, ApiError } from "@/lib/api/client";

export async function downloadResponsesCsv(campaignId: number, includeFreeText: boolean) {
  const response = await fetch(
    apiUrl(`/admin/campaigns/${campaignId}/exports/responses.csv?include_free_text=${includeFreeText}`),
    { credentials: "include" },
  );
  if (!response.ok) {
    let message = "The CSV export could not be downloaded.";
    let code: string | undefined;
    try {
      const body = await response.json() as { error?: { code?: string; message?: string } };
      message = body.error?.message ?? message;
      code = body.error?.code;
    } catch { /* Keep the safe fallback. */ }
    throw new ApiError(message, response.status, code);
  }
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filename = disposition.match(/filename="([^"]+)"/)?.[1] ?? "campaign-responses.csv";
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
