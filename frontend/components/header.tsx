"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Home" },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/live-aqi", label: "Live AQI" },
  { href: "/map", label: "Map" },
  { href: "/state", label: "State" },
  { href: "/city", label: "City" },
  { href: "/pollutants", label: "Pollutants" },
  { href: "/historical", label: "Historical" },
  { href: "/data", label: "Data" },
  { href: "/statistics", label: "Stats" },
  { href: "/about", label: "About" },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/" || pathname === "/home";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Header() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-30 border-b border-gray-200 bg-white">
      <div className="mx-auto flex h-16 max-w-[1600px] items-center justify-between gap-6 px-6">
        <Link href="/" className="flex items-center gap-3">
          <span className="text-2xl font-bold text-primary">India AQI</span>
          <span className="hidden text-sm text-muted sm:inline">
            Analytics Platform
          </span>
        </Link>

        <nav className="hidden items-center gap-5 text-sm lg:flex">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={
                isActive(pathname, item.href)
                  ? "font-medium text-primary underline underline-offset-4"
                  : "text-gray-700 hover:text-primary"
              }
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <a
          href="https://airquality.cpcb.gov.in/ccr_docs/How_AQI_Calculated.pdf"
          target="_blank"
          rel="noopener noreferrer"
          className="hidden text-sm text-primary underline underline-offset-4 xl:inline"
        >
          CPCB Methodology
        </a>
      </div>
    </header>
  );
}
