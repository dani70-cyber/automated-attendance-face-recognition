import { useState } from "react";
import { api, setCsrfToken } from "../api.js";

export default function Login({ onLoggedIn }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const d = await api("/auth/login", { method: "POST", body: { username, password } });
      setCsrfToken(d.csrf_token);
      setPassword("");
      onLoggedIn(d.user);
    } catch (err) {
      setError(err.message);   // backend gives one generic message for every login failure
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <h1>Face Attendance</h1>
      <form className="card" onSubmit={submit}>
        <label>Username
          <input value={username} onChange={(e) => setUsername(e.target.value)}
                 autoComplete="username" autoFocus required />
        </label>
        <label>Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete="current-password" required />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
      </form>
    </main>
  );
}