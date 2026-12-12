"""TDC editing standard, version 1 (docs/06-content/tieu-chuan-dung-tdc.md).

Numbers here must match that document. Quick fixes the Director picks after "Cần sửa" are
Overrides; every run records the values it really used.
"""
from dataclasses import asdict, dataclass, field

STANDARD_VERSION = "1.1"  # 1.1: end-of-video notice (ADR-0013)

WIDTH, HEIGHT, FPS = 1080, 1920, 30
MIN_DURATION_SEC = 60.0  # must be strictly longer (ADR-0004)
TARGET_DURATION_SEC = (75.0, 95.0)
MAX_DURATION_SEC = 180.0

HEAD_PAD_SEC = 0.15
TAIL_PAD_SEC = 0.25
MAX_PAUSE_SEC = 0.6  # longer pauses inside or between sentences are shortened ...
KEPT_PAUSE_SEC = 0.25  # ... to this
SILENCE_CHECK_SEC = 0.8  # acceptance: no pause this long left in the output

MATCH_OK = 0.90
MATCH_MIN = 0.75  # below this nothing is rendered

SUB_FONT = "Be Vietnam Pro"
SUB_FONT_FILE = "BeVietnamPro-Bold.ttf"
SUB_COLOR = "#FFFFFF"
HIGHLIGHT_COLOR = "#FFD400"
SUB_OUTLINE = 4
SUB_MAX_CHARS = 30
SUB_MAX_LINES = 2
SUB_MIN_SEC, SUB_MAX_SEC = 0.8, 5.0

BIG_TEXT_SIZE = 96
BIG_TEXT_TOP = 300
BIG_TEXT_SEC = (2.5, 4.0)
NOTE_TEXT_SIZE = 44
LEGAL_TEXT_SIZE = 40  # end-of-video notice, standard section 10
LEGAL_TOP = 1000
LEGAL_SEC = 4.0
INSERT_MAX = 900
INSERT_CENTER_Y = 860
SAFE_X = (60, 960)

ZOOM = 1.08
LOUDNESS_LUFS = -14.0
LOUDNESS_TOLERANCE = 1.0
TRUE_PEAK_DB = -1.0
MIN_NOISE_GAIN_DB = 6.0

DENOISE_LEVELS = {"tat": 0, "nhe": 6, "vua": 12, "manh": 20}  # dB of noise reduction


@dataclass
class Overrides:
    """Quick fixes available on the Dashboard after "Cần sửa" (PRD section 7)."""

    sub_size: int = 64
    sub_bottom: int = 420  # px from the bottom edge to the bottom of the subtitle
    zoom: bool = True
    kept_pause_sec: float = KEPT_PAUSE_SEC
    denoise: str = "vua"
    drop_ranges: list[tuple[float, float]] = field(default_factory=list)  # seconds in the previous version

    def validate(self) -> None:
        if not 40 <= self.sub_size <= 110:
            raise ValueError("Cỡ phụ đề phải trong khoảng 40–110.")
        if not 360 <= self.sub_bottom <= 900:
            raise ValueError("Vị trí phụ đề phải cách mép dưới 360–900 điểm ảnh.")
        if not 0.1 <= self.kept_pause_sec <= MAX_PAUSE_SEC:
            raise ValueError("Khoảng lặng giữ lại phải trong khoảng 0,1–0,6 giây.")
        if self.denoise not in DENOISE_LEVELS:
            raise ValueError("Mức giảm ồn: tat, nhe, vua hoặc manh.")
        for a, b in self.drop_ranges:
            if not 0 <= a < b:
                raise ValueError("Đoạn bỏ phải có giây bắt đầu nhỏ hơn giây kết thúc.")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "Overrides":
        data = dict(data or {})
        data["drop_ranges"] = [tuple(r) for r in data.get("drop_ranges", [])]
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"Chỉnh nhanh không có: {', '.join(sorted(unknown))}")
        o = cls(**data)
        o.validate()
        return o
