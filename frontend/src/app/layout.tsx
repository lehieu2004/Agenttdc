import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TDC AI Enterprise",
  description: "Kịch bản, sản xuất và phê duyệt video của TDC",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
