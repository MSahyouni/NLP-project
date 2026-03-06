import React from "react";

function LegacyUiFrame({ src = "/legacy-ui/index.html", height = "100vh" }) {
  return /* @__PURE__ */ React.createElement(
    "iframe",
    {
      src,
      title: "Basir OSINT UI",
      style: { width: "100%", height, border: "0" }
    }
  );
}
export {
  LegacyUiFrame
};
