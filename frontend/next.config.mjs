/** @type {import('next').NextConfig} */
const nextConfig = {
  // Văn phòng ảo 3D là trang tĩnh trong public/van-phong/ (dựng bằng docs/tien-do/tinh_van_phong.py).
  async rewrites() {
    return [{ source: "/van-phong", destination: "/van-phong/index.html" }];
  },
};

export default nextConfig;
