import { useEffect, useState } from "react";

export default function App() {
  // checking -> ok / down
  const [status, setStatus] = useState("checking");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d) => setStatus(d.status === "ok" ? "ok" : "down"))
      .catch(() => setStatus("down"));
  }, []);

  const color = { ok: "#16a34a", down: "#dc2626", checking: "#ca8a04" }[status];

  return (
    <main style={{ fontFamily: "system-ui", maxWidth: 480, margin: "15vh auto", textAlign: "center" }}>
      <h1>Face Attendance</h1>
      <p>Backend status:</p>
      <strong style={{ color, fontSize: 24 }}>{status.toUpperCase()}</strong>
    </main>
  );
}
