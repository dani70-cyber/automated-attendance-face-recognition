import { useCallback, useEffect, useState } from "react";
import { api, setCsrfToken, setUnauthorizedHandler } from "./api.js";
import Login from "./pages/Login.jsx";
import Students from "./pages/Students.jsx";
import Courses from "./pages/Courses.jsx";
import ClassSessions from "./pages/ClassSessions.jsx";
import Attendance from "./pages/Attendance.jsx";
import "./admin.css";

const TABS = [
  { id: "students", label: "Students", Page: Students },
  { id: "courses", label: "Courses", Page: Courses },
  { id: "sessions", label: "Class sessions", Page: ClassSessions },
  { id: "attendance", label: "Attendance", Page: Attendance },
];

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);   // false until /auth/me has answered
  const [tab, setTab] = useState("students");

  const clearSession = useCallback(() => { setCsrfToken(""); setUser(null); }, []);

  useEffect(() => {
    setUnauthorizedHandler(clearSession);        // expired session -> back to login
    api("/auth/me")
      .then((d) => { setCsrfToken(d.csrf_token); setUser(d.user); })
      .catch(() => {})                            // 401 just means "not logged in"
      .finally(() => setReady(true));
  }, [clearSession]);

  async function logout() {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* clear locally anyway */ }
    clearSession();
  }

  if (!ready) return <main className="login"><p>Loading...</p></main>;
  if (!user) return <Login onLoggedIn={setUser} />;

  const { Page } = TABS.find((t) => t.id === tab);
  return (
    <div className="shell">
      <header>
        <strong>Face Attendance</strong>
        <nav>
          {TABS.map((t) => (
            <button key={t.id} className={t.id === tab ? "tab active" : "tab"} onClick={() => setTab(t.id)}>{t.label}</button>
          ))}
        </nav>
        <span className="who">{user.username} ({user.role})</span>
        <button onClick={logout}>Log out</button>
      </header>
      <main><Page user={user} /></main>
    </div>
  );
}