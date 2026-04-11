import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-[60vh] w-full max-w-[900px] items-center justify-center px-6 py-16">
      <section className="w-full rounded-3xl border border-[#d9d5c6] bg-white/90 p-8 text-center shadow-panel backdrop-blur">
        <h1 className="font-kufi text-2xl font-bold text-[#1f1f1f]">الصفحة غير موجودة</h1>
        <p className="mt-3 text-sm text-[#6a6465]">الرابط الذي طلبته غير متاح حاليًا داخل واجهة Basir.</p>
        <Link
          href="/"
          className="mt-5 inline-flex rounded-xl border border-[#054239] bg-[#054239] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#032c22]"
        >
          العودة إلى لوحة المتابعة
        </Link>
      </section>
    </main>
  );
}
