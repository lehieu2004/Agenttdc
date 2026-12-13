/** @type {import('next').NextConfig} */

// Máy chủ Python (FastAPI) chạy cùng máy. Trình duyệt chỉ gọi /api/... trên cùng địa chỉ với trang quản trị,
// Next.js chuyển tiếp sang đây — nhờ vậy cả hệ thống chỉ cần mở MỘT địa chỉ ra mạng (xem decisions/0015).
const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const nextConfig = {
  experimental: {
    // Dựng video, chép lời có thể lâu: cho phép chờ máy chủ tới 10 phút thay vì 30 giây mặc định.
    proxyTimeout: 600_000,
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` },
      // Văn phòng ảo 3D là trang tĩnh trong public/van-phong/ (dựng bằng docs/tien-do/tinh_van_phong.py).
      { source: "/van-phong", destination: "/van-phong/index.html" },
    ];
  },
};

export default nextConfig;
