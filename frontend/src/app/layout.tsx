import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "TDC AI Enterprise — Command Center",
  description: "Dashboard quản trị tập trung & Approval Center cho TDC AI Enterprise",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi">
      <body
        style={{
          margin: 0,
          fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
          backgroundColor: "#0b0f19",
          color: "#e2e8f0",
        }}
      >
        {children}
      </body>
    </html>
  );
}
