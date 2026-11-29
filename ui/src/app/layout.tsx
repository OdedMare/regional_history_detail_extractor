import type { Metadata } from "next";
import "@/styles/tokens.css";
import "@/styles/app.css";

// Set before paint so a dark-mode visitor never sees a white flash.
const themeScript = `
(() => {
  const system = () => matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  try {
    const stored = localStorage.getItem("rhx.theme");
    document.documentElement.dataset.theme = stored === "light" || stored === "dark" ? stored : system();
  } catch {
    document.documentElement.dataset.theme = system();
  }
})();`;

export const metadata: Metadata = {
  title: "חילוץ פרטי דיווח",
  description: "זמן ומיקום מתוך דיווח מבצעי, עם תהליך המחשבה",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="he" dir="rtl" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
