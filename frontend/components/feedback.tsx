import React from "react";
import { API_BASE } from "@/lib/api";

export function Loading({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex min-h-60 items-center justify-center text-muted">
      {label}
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="mb-6 flex flex-col gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between">
      <span>
        Could not reach the API: {message}. Make sure the backend is running at{" "}
        <code className="rounded bg-white px-1">{API_BASE}</code>.
      </span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-md border border-red-300 bg-white px-3 py-1 font-medium hover:bg-red-100"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-gray-300 bg-white p-6 text-sm text-muted">
      <p className="mb-1 font-medium text-secondary">{title}</p>
      {children}
    </div>
  );
}
