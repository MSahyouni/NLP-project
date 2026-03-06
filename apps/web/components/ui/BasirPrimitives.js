import React from "react";
function joinClasses(...classes) {
  return classes.filter(Boolean).join(" ");
}
function BasirButton({ variant = "default", className, ...props }) {
  return /* @__PURE__ */ React.createElement("button", { className: joinClasses("basir-btn", "btn", `basir-btn-${variant}`, className), ...props });
}
function BasirPanel({ as = "section", className, ...props }) {
  const Tag = as;
  return /* @__PURE__ */ React.createElement(Tag, { className: joinClasses("basir-panel", "card", className), ...props });
}
function BasirToolbar({ className, ...props }) {
  return /* @__PURE__ */ React.createElement("section", { className: joinClasses("basir-toolbar", className), ...props });
}
export {
  BasirButton,
  BasirPanel,
  BasirToolbar
};
