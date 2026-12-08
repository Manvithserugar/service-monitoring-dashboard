import { Suspense } from "react";

import { UsageDashboard } from "@/components/usage-dashboard";

function DashboardFallback() {
  return (
    <main className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <p className="text-sm text-slate-500">Loading operational data…</p>
    </main>
  );
}

export default function Home() {
  return (
    <Suspense fallback={<DashboardFallback />}>
      <UsageDashboard />
    </Suspense>
  );
}
