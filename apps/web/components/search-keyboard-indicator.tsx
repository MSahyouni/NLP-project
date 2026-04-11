"use client";

import { Search } from "lucide-react";

interface SearchKeyboardIndicatorProps {
  onClick?: () => void;
}

/**
 * Keyboard indicator showing Cmd+K / Ctrl+K shortcut
 * Can be placed in header, navbar, or footer
 */
export function SearchKeyboardIndicator({
  onClick
}: SearchKeyboardIndicatorProps) {
  return (
    <button
      onClick={onClick}
      data-testid="open-search-modal"
      className="inline-flex items-center gap-2 rounded-lg border border-[#d4ccb8] bg-white px-3 py-1.5 text-sm hover:bg-[#f9f8f5] transition"
    >
      <Search className="h-4 w-4 text-[#6a6465]" />
      <span className="text-[#6a6465]">البحث</span>
      <span className="ml-2 inline-flex items-center gap-1">
        <kbd className="rounded border border-[#d4ccb8] bg-[#fbfaf6] px-1.5 py-0.5 text-xs font-semibold text-[#6a6465]">
          Ctrl
        </kbd>
        <span className="text-[#c4beb0]">+</span>
        <kbd className="rounded border border-[#d4ccb8] bg-[#fbfaf6] px-1.5 py-0.5 text-xs font-semibold text-[#6a6465]">
          K
        </kbd>
      </span>
    </button>
  );
}
