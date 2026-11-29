"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

export function CopyButton({ text, label = "העתק" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard blocked (http, permissions): nothing to do
    }
  }
  return (
    <button type="button" className="chip-button" onClick={copy} aria-label={label}>
      {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? "הועתק" : label}
    </button>
  );
}
