import Link from 'next/link';

export default function Home() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900">
      <div className="max-w-7xl mx-auto px-4 py-20">
        <div className="text-center mb-12">
          <h1 className="text-5xl font-bold text-white mb-4">
            NLP AI Platform
          </h1>
          <p className="text-xl text-slate-300 mb-8">
            Advanced Natural Language Processing with RAG
          </p>
          
          <div className="flex gap-4 justify-center">
            <Link
              href="/dashboard"
              className="px-8 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition"
            >
              Dashboard
            </Link>
            <Link
              href="/ai"
              className="px-8 py-3 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition"
            >
              AI Chat
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
