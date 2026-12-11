import { useState } from "react";
import { ApiError, login } from "@/lib/api";
import { requiredField } from "./ui";

export function LoginForm({ message, onLogin }: { message: string; onLogin: (token: string) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(message);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      onLogin((await login(username.trim(), password)).token);
    } catch (err) {
      setPassword("");
      setError(
        err instanceof ApiError
          ? "Sai thông tin đăng nhập hoặc tài khoản đang tạm khóa."
          : "Không kết nối được máy chủ. Hãy kiểm tra cửa sổ backend."
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="login">
      <form className="stack" onSubmit={submit}>
        <div>
          <h1>TDC AI Enterprise</h1>
          <p className="muted">Đăng nhập để xem kịch bản hôm nay</p>
        </div>
        {error && <div className="notice bad" role="alert" style={{ margin: 0 }}>{error}</div>}
        <label className="field">
          Tên đăng nhập
          <input id="username" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} {...requiredField} />
        </label>
        <label className="field">
          Mật khẩu
          <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} {...requiredField} />
        </label>
        <button className="btn primary" disabled={busy}>{busy ? "Đang đăng nhập..." : "Đăng nhập"}</button>
      </form>
    </main>
  );
}
