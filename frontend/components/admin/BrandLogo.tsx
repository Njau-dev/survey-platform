import Image from "next/image";
import Link from "next/link";

type BrandLogoProps = {
  compact?: boolean;
  inverse?: boolean;
};

export function BrandLogo({ compact = false, inverse = false }: BrandLogoProps) {
  return (
    <Link
      href="/dashboard"
      className="flex min-w-0 items-center gap-3 rounded-xl focus-visible:outline-offset-4"
      aria-label="TVET Prime Surveys dashboard"
    >
      {compact ? (
        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#1769e0] shadow-[0_8px_22px_rgba(23,105,224,0.28)]">
          <svg viewBox="0 0 32 32" className="size-6" aria-hidden="true">
            <path d="M7 8.5h18v4H7z" fill="white" />
            <path d="M10 14.5h5V24h-5zM18 14.5h4V24h-4z" fill="white" opacity=".88" />
          </svg>
        </span>
      ) : (
        <span className={`flex h-11 min-w-0 items-center gap-2.5 rounded-xl ${inverse ? "bg-white px-2.5" : ""}`}>
          <Image
            src="/images/logo.png"
            alt="TVET Prime"
            width={112}
            height={50}
            priority
            className="h-auto w-24 shrink-0"
          />
          <span className={`h-6 w-px shrink-0 ${inverse ? "bg-slate-200" : "bg-slate-200"}`} />
          <span className="text-[9px] font-bold leading-3 tracking-[0.14em] text-slate-500">
            SURVEY<br />PLATFORM
          </span>
        </span>
      )}
    </Link>
  );
}
