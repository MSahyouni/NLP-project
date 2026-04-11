"use client";

import { useEffect } from "react";

export default function Error({
  error,
  reset
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Keep error logged for browser debugging while showing a user-friendly message.
    console.error("App route error:", error);
  }, [error]);

  return (
    <main className="mx-auto flex min-h-[60vh] w-full max-w-[900px] items-center justify-center px-6 py-16">
      <section className="w-full rounded-3xl border border-[#e1b7bf] bg-white/90 p-8 text-center shadow-panel backdrop-blur">
        <h1 className="font-kufi text-2xl font-bold text-[#7d1f2d]">حدث خطأ غير متوقع</h1>
        <p className="mt-3 text-sm text-[#5f5b5c]">
          تعذر تحميل واجهة المتابعة بشكل كامل. يمكنك إعادة المحاولة الآن.
        </p>
        <button
          type="button"
          onClick={() => reset()}
          className="mt-5 rounded-xl border border-[#6b1f2a] bg-[#6b1f2a] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#4a151e]"
        >
          إعادة المحاولة
        </button>
      </section>
    </main>
  );
}
