export function GET() {
  return Response.json(
    { status: "ok", service: "survey-frontend" },
    { headers: { "Cache-Control": "no-store" } },
  );
}
