"""Tính dữ liệu cho Văn phòng ảo 3D từ các tệp tiến độ.

Đọc: van-phong.json (nhân sự), viec.json (việc, xong 0/1), hang-muc.json (tình trạng).
Ghi: van-phong-du-lieu.json — đúng nội dung cần đẩy vào tài liệu `van-phong/hien-tai`
của trang Văn phòng ảo (db_write, op "set").

Quy tắc trạng thái của một Agent có gắn hạng mục (hm):
- "chay"    : tình trạng hạng mục bắt đầu bằng "Đang chạy", hoặc xong 100% việc.
- "xay"     : đã xong ít nhất 1 việc nhưng chưa chạy thật.
- "du_kien" : chưa có việc nào xong, hoặc chưa gắn hạng mục.
Con người luôn là "nguoi".

Chạy:  python docs/tien-do/tinh_van_phong.py
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Asia/Ho_Chi_Minh không đổi giờ theo mùa; dùng UTC+7 cố định để chạy được cả trên Windows thiếu dữ liệu múi giờ.
VN_TZ = timezone(timedelta(hours=7))


def _load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def build() -> dict:
    office = _load("van-phong.json")
    tasks = _load("viec.json")
    items = {h["hm"]: h for h in _load("hang-muc.json")}

    count: dict[str, list[int]] = {}
    for t in tasks:
        c = count.setdefault(t["hm"], [0, 0])
        c[0] += int(t.get("xong", 0))
        c[1] += 1

    people = []
    for p in office["nhan_su"]:
        row = {k: v for k, v in p.items()}
        if p.get("loai") == "nguoi":
            row["trang_thai"] = "nguoi"
        else:
            hm = p.get("hm")
            done, total = count.get(hm, [0, 0]) if hm else (0, 0)
            pct = round(done * 100 / total) if total else 0
            info = items.get(hm, {}) if hm else {}
            status = info.get("tinh_trang", "")
            if hm and (status.startswith("Đang chạy") or (total and done == total)):
                state = "chay"
            elif done > 0:
                state = "xay"
            else:
                state = "du_kien"
            row.update(trang_thai=state, phan_tram=pct, viec_xong=done, viec_tong=total,
                       tinh_trang=status, tiep_theo=info.get("tiep_theo", ""))
        people.append(row)

    now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M")
    return {"cap_nhat": now, "phong": office["phong"], "luong_duyet": office["luong_duyet"], "nhan_su": people}


def main() -> None:
    data = build()
    out = HERE / "van-phong-du-lieu.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    states: dict[str, int] = {}
    for p in data["nhan_su"]:
        states[p["trang_thai"]] = states.get(p["trang_thai"], 0) + 1
    print(f"Đã ghi {out.name}: {len(data['nhan_su'])} nhân sự {states}")

    seed = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    # Để mở thẳng tệp mẫu van-phong-ao.html (kể cả khi trình duyệt mở lại sau khởi động máy) vẫn thấy đủ người.
    (HERE / "van-phong-du-lieu.js").write_text(f"window.VP_SEED={seed};\n", encoding="utf-8")

    # Trang để đăng: mẫu van-phong-ao.html + dữ liệu dự phòng nhúng sẵn (khi trang chưa đọc được dữ liệu trực tuyến).
    tpl = HERE / "van-phong-ao.html"
    if tpl.exists():
        page = "\n".join(
            line for line in tpl.read_text(encoding="utf-8").split("\n") if "<!--CHI-MAU" not in line
        ).replace("SEED_JSON", seed, 1)
        dist = HERE / ".dist" / "index.html"
        dist.parent.mkdir(exist_ok=True)
        dist.write_text(page, encoding="utf-8")
        print(f"Đã dựng trang: {dist}")
        # Bản cho trang web (Vercel): phục vụ tại /van-phong; cập nhật khi chạy lại lệnh này rồi git push.
        web = HERE.parents[1] / "frontend" / "public" / "van-phong" / "index.html"
        web.parent.mkdir(parents=True, exist_ok=True)
        web.write_text(page, encoding="utf-8")
        print(f"Đã dựng trang web: {web}")


if __name__ == "__main__":
    main()
