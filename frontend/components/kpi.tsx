import React from "react";

interface KPIProps {
  value: number | string;
  label: string;
  suffix?: string;
  className?: string;
}

export function KPI({ value, label, suffix = "", className = "" }: KPIProps) {
  return (
    <div className={`flex items-center gap-2 ${className}`}>
      <span className="text-3xl font-bold text-primary">{value}</span>
      <span className="text-sm text-muted">
        {label}
        {suffix}
      </span>
    </div>
  );
}
