export default function Loading() {
  return (
    <main className="mx-auto flex min-h-[60vh] w-full max-w-[900px] items-center justify-center px-6 py-16">
      <section className="w-full rounded-3xl border border-[#d9d5c6] bg-white/85 p-8 text-center shadow-panel backdrop-blur">
        <div className="mx-auto mb-4 h-12 w-12 animate-spin rounded-full border-4 border-[#d4ccb8] border-t-[#6b1f2a]" />
        <h1 className="font-kufi text-xl font-bold text-[#1f1f1f]">جاري تحميل غرفة المتابعة</h1>
        <p className="mt-2 text-sm text-[#6a6465]">يتم تجهيز البيانات واللوحات، يرجى الانتظار قليلًا...</p>
      </section>
    </main>
  );
}
