import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const hasSession =
    request.cookies.has("access_token") || request.cookies.has("refresh_token");
  const isLogin = request.nextUrl.pathname === "/login";

  if (!hasSession && !isLogin) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("from", request.nextUrl.pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/login",
    "/dashboard/:path*",
    "/campaigns/:path*",
    "/templates/:path*",
    "/institutions/:path*",
    "/versions/:path*",
    "/users/:path*",
    "/audit-logs/:path*",
  ],
};
