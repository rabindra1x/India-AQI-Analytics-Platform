"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "Home", exact: true },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/live-aqi", label: "Live AQI Tracker" },
  { href: "/map", label: "India Map" },
  { href: "/state", label: "State Analysis" },
  { href: "/city", label: "City Analysis" },
  { href: "/pollutants", label: "Pollutants" },
  { href: "/historical", label: "Historical" },
  { href: "/data", label: "Data Explorer" },
  { href: "/statistics", label: "Statistical" },
  { href: "/about", label: "About" },
];

export function Sidebar() {
  const pathname = usePathname();

  const isActive = (href: string, exact?: boolean) => {
    if (exact) return pathname === href || pathname === "/home";
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  return (
    <aside className="hidden w-56 shrink-0 border-r border-gray-200 bg-white md:block">
      <div className="sticky top-16 px-3 py-6">
        <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-wide text-muted">
          Navigate
        </p>
        <nav className="space-y-1">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={
                "block rounded-md px-3 py-2 text-sm transition-colors " +
                (isActive(link.href, link.exact)
                  ? "bg-primary font-medium text-white"
                  : "text-gray-700 hover:bg-gray-100 hover:text-primary")
              }
            >
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </aside>
  );
}
