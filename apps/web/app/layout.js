import React from "react";
import Script from "next/script";
import { Cairo } from "next/font/google";
import { Providers } from "./providers";
import "../styles/globals.css";
const cairo = Cairo({ subsets: ["arabic", "latin"], weight: ["400", "600", "700"] });
const metadata = {
  title: "\u0628\u0635\u064A\u0631",
  description: "\u0645\u0646\u0635\u0629 \u0639\u0631\u0628\u064A\u0629 \u0644\u062A\u062D\u0644\u064A\u0644 \u0627\u0644\u0623\u062E\u0628\u0627\u0631 \u0648\u0627\u0644\u0628\u064A\u0627\u0646\u0627\u062A \u0627\u0644\u0645\u0641\u062A\u0648\u062D\u0629 \u0648\u0641\u0642 \u0645\u0646\u0647\u062C\u064A\u0629 OSINT\u060C \u0648\u0645\u0637\u0648\u0651\u0631\u0629 \u0628\u0627\u0633\u062A\u062E\u062F\u0627\u0645 FastAPI \u0648Next.js",
  icons: {
    icon: "/favicon.png",
    shortcut: "/favicon.png",
    apple: "/favicon.png"
  }
};
function RootLayout({
  children
}) {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || "";
  return /* @__PURE__ */ React.createElement("html", { lang: "ar" }, /* @__PURE__ */ React.createElement("body", { className: cairo.className }, /* @__PURE__ */ React.createElement(
    Script,
    {
      id: "basir-runtime-config",
      strategy: "beforeInteractive",
      dangerouslySetInnerHTML: {
        __html: `window.__BASIR_API_BASE_URL = ${JSON.stringify(apiBase)};`
      }
    }
  ), /* @__PURE__ */ React.createElement(Providers, null, children)));
}
export {
  RootLayout as default,
  metadata
};
