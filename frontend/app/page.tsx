import DemandIntakeHost from "@/components/DemandIntakeHost";

const apiBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export default function Home() {
  return (
    <main className="min-h-screen">
      <div className="mx-auto w-full max-w-[1500px] px-2 py-4 sm:px-4">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 pb-1 pt-2 text-xs text-slate-500 sm:text-sm">
          <span className="font-semibold uppercase tracking-wider text-slate-700">
            Next.js demo host
          </span>
          <div className="flex flex-wrap items-center gap-4">
            <span>
              Component source:{" "}
              <code className="rounded bg-white px-1.5 py-0.5 text-slate-700 ring-1 ring-slate-200">
                web-component/
              </code>
            </span>
            <a
              className="font-semibold text-indigo-600 underline-offset-4 hover:underline"
              href={`${apiBase}/docs`}
              target="_blank"
              rel="noreferrer"
            >
              API docs ↗
            </a>
          </div>
        </div>

        <DemandIntakeHost apiBase={apiBase} />

        <p className="px-4 pb-6 text-center text-xs text-slate-500">
          Start the backend on port 8000 for live parsing, or use{" "}
          <strong>Load demo payload</strong> to explore the contract offline.
          Approval is a mock gate; nothing is submitted to Clarity.
        </p>
      </div>
    </main>
  );
}
