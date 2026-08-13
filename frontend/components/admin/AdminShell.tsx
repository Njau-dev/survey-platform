"use client";

import {
  Building2,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  GitBranch,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  Megaphone,
  PanelLeftClose,
  PanelLeftOpen,
  ScrollText,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { BrandLogo } from "@/components/admin/BrandLogo";
import {
  type AdminUser,
  getCurrentUser,
  logout,
  refreshSession,
} from "@/lib/auth/session";

const navigation = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Templates", href: "/templates", icon: ClipboardList },
  { label: "Campaigns", href: "/campaigns", icon: Megaphone },
  { label: "Institutions", href: "/institutions", icon: Building2 },
  { label: "Versions", href: "/versions", icon: GitBranch },
  { label: "Admin users", href: "/users", icon: Users },
  { label: "Audit logs", href: "/audit-logs", icon: ScrollText },
];

function matchesPath(pathname: string, href: string) {
  return pathname === href || pathname.startsWith(`${href}/`);
}

function titleForPath(pathname: string) {
  if (/^\/campaigns\/\d+\/analytics$/.test(pathname)) return "Campaign analytics";
  if (/^\/campaigns\/\d+\/exports$/.test(pathname)) return "Campaign exports";
  if (/^\/campaigns\/\d+\/institutions$/.test(pathname)) return "Campaign institutions & links";
  if (/^\/campaigns\/\d+$/.test(pathname)) return "Campaign details";
  if (/^\/templates\/\d+\/preview$/.test(pathname)) return "Questionnaire preview";
  if (/^\/templates\/\d+\/builder$/.test(pathname)) return "Template builder";
  if (/^\/templates\/\d+\/versions\/\d+$/.test(pathname)) return "Version review";
  if (/^\/templates\/\d+$/.test(pathname)) return "Template details";
  if (/^\/institutions\/\d+$/.test(pathname)) return "Institution details";
  return navigation.find((item) => matchesPath(pathname, item.href))?.label ?? "Dashboard";
}

type BreadcrumbItem = {
  label: string;
  href?: string;
};

function breadcrumbsForPath(pathname: string): BreadcrumbItem[] {
<<<<<<< HEAD
  const items: BreadcrumbItem[] = [{ label: "Home", href: "/dashboard" }];
=======
  const items: BreadcrumbItem[] = [{ label: "🏠", href: "/dashboard" }];
>>>>>>> 43d4582 (feat: add favicon and hierarchical breadcrumbs)

  if (pathname === "/dashboard") {
    items.push({ label: "Dashboard" });
    return items;
  }

  if (pathname.startsWith("/templates")) {
    items.push({ label: "Templates", href: "/templates" });
    const templateMatch = pathname.match(/^\/templates\/(\d+)(?:\/|$)/);
    if (!templateMatch) return items;

    const templateHref = `/templates/${templateMatch[1]}`;
    items.push({ label: "Template viewer", href: templateHref });
    if (pathname.endsWith("/builder")) items.push({ label: "Template builder" });
    else if (pathname.endsWith("/preview")) items.push({ label: "Questionnaire preview" });
    else if (/\/versions\/\d+$/.test(pathname)) items.push({ label: "Version review" });
    return items;
  }

  if (pathname.startsWith("/campaigns")) {
    items.push({ label: "Campaigns", href: "/campaigns" });
    const campaignMatch = pathname.match(/^\/campaigns\/(\d+)(?:\/|$)/);
    if (!campaignMatch) return items;

    const campaignHref = `/campaigns/${campaignMatch[1]}`;
    items.push({ label: "Campaign viewer", href: campaignHref });
    if (pathname.endsWith("/analytics")) items.push({ label: "Campaign analytics" });
    else if (pathname.endsWith("/exports")) items.push({ label: "Campaign exports" });
    else if (pathname.endsWith("/institutions")) items.push({ label: "Institutions & links" });
    return items;
  }

  if (pathname.startsWith("/institutions")) {
    items.push({ label: "Institutions", href: "/institutions" });
    const institutionMatch = pathname.match(/^\/institutions\/(\d+)$/);
    if (institutionMatch) items.push({ label: "Institution viewer" });
    return items;
  }

  items.push({ label: titleForPath(pathname) });
  return items;
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

function Sidebar({
  collapsed,
  mobileOpen,
  pathname,
  onClose,
}: {
  collapsed: boolean;
  mobileOpen: boolean;
  pathname: string;
  onClose: () => void;
}) {
  return (
    <>
      <button
        aria-label="Close navigation"
        className={`fixed inset-0 z-40 bg-slate-950/35 backdrop-blur-[2px] transition-opacity lg:hidden ${mobileOpen ? "opacity-100" : "pointer-events-none opacity-0"}`}
        onClick={onClose}
      />
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[272px] flex-col border-r border-white/8 bg-[#101828] text-white shadow-2xl transition-[transform,width] duration-300 ease-out lg:translate-x-0 lg:shadow-none ${mobileOpen ? "translate-x-0" : "-translate-x-full"} ${collapsed ? "lg:w-[88px]" : "lg:w-[272px]"}`}
      >
        <div className={`flex h-[76px] items-center border-b border-white/8 ${collapsed ? "lg:justify-center lg:px-3" : "px-6"}`}>
          <BrandLogo compact={collapsed} inverse />
          <button
            className="ml-auto grid size-9 place-items-center rounded-lg text-slate-400 transition hover:bg-white/8 hover:text-white lg:hidden"
            onClick={onClose}
            aria-label="Close navigation"
          >
            <X className="size-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-6" aria-label="Admin navigation">
          {!collapsed && (
            <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.18em] text-slate-500">WORKSPACE</p>
          )}
          {navigation.map((item) => {
            const active = matchesPath(pathname, item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                title={collapsed ? item.label : undefined}
                className={`group relative flex h-11 items-center gap-3 rounded-xl px-3 text-sm font-medium transition-all ${active ? "bg-[#1769e0] text-white shadow-[0_8px_20px_rgba(23,105,224,0.22)]" : "text-slate-400 hover:bg-white/6 hover:text-white"} ${collapsed ? "lg:justify-center" : ""}`}
              >
                <Icon className="size-[19px] shrink-0" strokeWidth={active ? 2.2 : 1.8} />
                <span className={collapsed ? "lg:hidden" : ""}>{item.label}</span>
                {active && !collapsed && <span className="ml-auto size-1.5 rounded-full bg-white/90" />}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-white/8 p-3">
          <div className={`mb-3 rounded-xl bg-white/[0.045] p-3 ${collapsed ? "lg:hidden" : ""}`}>
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-300">
              <ShieldCheck className="size-4 text-[#5da1ff]" />
              Secure admin area
            </div>
            <p className="mt-1.5 text-[11px] leading-4 text-slate-500">TVET Prime Survey Platform</p>
          </div>
        </div>
      </aside>
    </>
  );
}

function Breadcrumbs({ pathname }: { pathname: string }) {
  const items = breadcrumbsForPath(pathname);
  return (
    <nav className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-[#1769e0] pl-2" aria-label="Breadcrumb">
      {items.map((item, index) => (
        <span key={`${item.label}-${index}`} className="inline-flex items-center gap-1.5">
          {index > 0 && <ChevronRight className="size-3.5 text-blue-300" aria-hidden="true" />}
          {item.href && index < items.length - 1 ? (
<<<<<<< HEAD
            <Link href={item.href} aria-label={index === 0 ? "Home" : undefined} className="transition hover:text-[#1053b6]">
              {index === 0 ? <Home className="size-3.5" aria-hidden="true" /> : item.label}
=======
            <Link href={item.href} aria-label={item.label === "🏠" ? "Home" : undefined} className="transition hover:text-[#1053b6]">
              {item.label}
>>>>>>> 43d4582 (feat: add favicon and hierarchical breadcrumbs)
            </Link>
          ) : (
            <span aria-current="page">{item.label}</span>
          )}
        </span>
      ))}
    </nav>
  );
}

function ProfileMenu({ user }: { user: AdminUser }) {
  const router = useRouter();
  const menuRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    function close(event: MouseEvent) {
      if (!menuRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, []);

  async function handleLogout() {
    setSigningOut(true);
    try {
      await logout();
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  return (
    <div className="relative" ref={menuRef}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex items-center gap-2.5 rounded-xl border border-slate-200 bg-white py-1.5 pl-1.5 pr-2 text-left shadow-sm transition hover:border-slate-300 hover:shadow"
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <span className="grid size-8 place-items-center rounded-lg bg-[#eaf2ff] text-xs font-bold text-[#1769e0]">
          {initials(user.full_name)}
        </span>
        <span className="hidden min-w-0 sm:block">
          <span className="block max-w-36 truncate text-xs font-semibold text-slate-800">{user.full_name}</span>
          <span className="mt-0.5 block text-[10px] text-slate-500">Administrator</span>
        </span>
        <ChevronDown className={`size-4 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div
          role="menu"
          className="animate-fade-in absolute right-0 top-[calc(100%+10px)] z-50 w-72 overflow-hidden rounded-2xl border border-slate-200 bg-white p-2 shadow-[0_18px_55px_rgba(16,24,40,0.16)]"
        >
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="flex items-center gap-3">
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#1769e0] text-sm font-bold text-white">
                {initials(user.full_name)}
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-900">{user.full_name}</p>
                <p className="mt-0.5 truncate text-xs text-slate-500">{user.email}</p>
              </div>
            </div>
            <span className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-1 text-[10px] font-semibold text-emerald-700">
              <span className="size-1.5 rounded-full bg-emerald-500" /> Active account
            </span>
          </div>
          <button
            role="menuitem"
            onClick={handleLogout}
            disabled={signingOut}
            className="mt-1 flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-700 transition hover:bg-red-50 hover:text-red-700 disabled:opacity-60"
          >
            <LogOut className="size-4" />
            {signingOut ? "Signing out…" : "Sign out"}
          </button>
        </div>
      )}
    </div>
  );
}

function LoadingScreen() {
  return (
    <div className="grid min-h-screen place-items-center bg-[#f4f7fb]">
      <div className="flex flex-col items-center gap-4">
        <BrandLogo />
        <span className="size-6 animate-spin rounded-full border-2 border-slate-200 border-t-[#1769e0]" aria-label="Loading" />
      </div>
    </div>
  );
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [user, setUser] = useState<AdminUser | null>(null);
  const isLogin = pathname === "/login";

  useEffect(() => {
    if (isLogin) return;
    let active = true;

    async function restoreUser() {
      try {
        const current = await getCurrentUser();
        if (active) setUser(current);
      } catch {
        try {
          const refreshed = await refreshSession();
          if (active) setUser(refreshed.user);
        } catch {
          await logout().catch(() => undefined);
          if (active) router.replace(`/login?from=${encodeURIComponent(pathname)}`);
        }
      }
    }
    void restoreUser();
    return () => {
      active = false;
    };
  }, [isLogin, pathname, router]);

  if (isLogin) return children;
  if (!user) return <LoadingScreen />;

  function toggleSidebar() {
    setCollapsed((value) => !value);
  }

  return (
    <div className="min-h-screen bg-[#f4f7fb]">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        pathname={pathname}
        onClose={() => setMobileOpen(false)}
      />

      <div className={`min-h-screen transition-[padding] duration-300 ease-out ${collapsed ? "lg:pl-[88px]" : "lg:pl-[272px]"}`}>
        <header className="sticky top-0 z-30 flex h-[76px] items-center border-b border-slate-200/90 bg-white/90 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <button
            onClick={() => setMobileOpen(true)}
            className="mr-3 grid size-10 place-items-center rounded-xl border border-slate-200 text-slate-600 lg:hidden"
            aria-label="Open navigation"
          >
            <Menu className="size-5" />
          </button>
          <button onClick={toggleSidebar} className="mr-3 hidden size-10 place-items-center rounded-xl border border-slate-200 text-slate-600 transition hover:bg-slate-50 hover:text-[#1769e0] lg:grid" title={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>{collapsed ? <PanelLeftOpen className="size-[18px]" /> : <PanelLeftClose className="size-[18px]" />}</button>
          <p className="text-sm font-bold text-slate-800">Admin workspace</p>
          <div className="ml-auto pl-3">
            <ProfileMenu user={user} />
          </div>
        </header>

        <main className="px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <div className="mx-auto max-w-[1600px]">
            <div className="mb-4"><Breadcrumbs pathname={pathname} /></div>
            <section className="min-h-[calc(100vh-190px)] rounded-2xl border border-slate-200/90 bg-white p-5 shadow-[0_1px_2px_rgba(16,24,40,0.02),0_8px_24px_rgba(16,24,40,0.035)] sm:p-7">
              {children}
            </section>
          </div>
        </main>
      </div>
    </div>
  );
}
