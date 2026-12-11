import { useEffect, useRef, useState } from "react";

/** Full-screen script reader for filming. */
export function Prompter({ lines, onClose }: { lines: string[]; onClose: () => void }) {
  const [size, setSize] = useState(44);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(50);
  const textRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    const el = textRef.current;
    if (!playing || !el) return;
    let frame = 0;
    let last = performance.now();
    let position = el.scrollTop;
    const step = (now: number) => {
      position += ((now - last) / 1000) * speed;
      last = now;
      el.scrollTop = position;
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [playing, speed]);

  return (
    <div className="prompter" role="dialog" aria-modal="true" aria-label="Đọc khi quay">
      <header>
        <button autoFocus className="btn primary" onClick={() => setPlaying(!playing)}>{playing ? "Tạm dừng" : "Chạy chữ"}</button>
        <button className="btn" onClick={() => setSpeed(Math.max(20, speed - 10))}>Chậm hơn</button>
        <button className="btn" onClick={() => setSpeed(Math.min(150, speed + 10))}>Nhanh hơn</button>
        <button className="btn" onClick={() => setSize(Math.max(28, size - 4))}>Chữ nhỏ</button>
        <button className="btn" onClick={() => setSize(Math.min(80, size + 4))}>Chữ lớn</button>
        <button className="btn" onClick={onClose}>Đóng</button>
      </header>
      <div className="text" ref={textRef} style={{ fontSize: size }}>
        {lines.map((line, i) => <p key={i}>{line}</p>)}
      </div>
    </div>
  );
}
