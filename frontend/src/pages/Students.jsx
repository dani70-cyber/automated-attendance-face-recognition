import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import EnrollPanel from "../components/EnrollPanel.jsx";

// Consent status comes from the backend (none | granted | withdrawn | expired).
const STATUS_CLASS = { granted: "ok", none: "muted", withdrawn: "bad", expired: "warn" };

function ConsentPanel({ student, onChanged }) {
  const [history, setHistory] = useState([]);
  const [version, setVersion] = useState("CF-v1");
  const [retention, setRetention] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api(`/students/${student.id}/consents`).then((d) => setHistory(d.consents)).catch((e) => setError(e.message));
  }, [student.id]);
  useEffect(load, [load]);

  async function run(call) {
    setError("");
    try {
      await call();
      load();
      onChanged();
    } catch (e) {
      setError(e.message);
    }
  }

  const grant = (e) => {
    e.preventDefault();
    run(() => api(`/students/${student.id}/consents`, {
      method: "POST",
      body: { consent_version: version, retention_until: retention || null },
    }));
  };

  const withdraw = () => {
    if (!window.confirm("Withdraw consent? All stored face templates for this student will be disabled.")) return;
    run(() => api(`/students/${student.id}/consents/withdraw`, { method: "POST" }));
  };

  return (
    <div className="panel">
      <h3>Consent for {student.display_name}</h3>
      {error && <p className="error" role="alert">{error}</p>}
      <form className="inline" onSubmit={grant}>
        <label>Form version
          <input value={version} onChange={(e) => setVersion(e.target.value)} maxLength={32} required />
        </label>
        <label>Keep until (optional)
          <input type="date" value={retention} onChange={(e) => setRetention(e.target.value)} />
        </label>
        <button type="submit" disabled={student.consent_status === "granted"}>Grant consent</button>
        <button type="button" className="danger" onClick={withdraw}
                disabled={student.consent_status !== "granted"}>Withdraw consent</button>
      </form>
      <table>
        <thead><tr><th>Version</th><th>Status</th><th>Granted</th><th>Withdrawn</th><th>Keep until</th></tr></thead>
        <tbody>
          {history.length === 0 && <tr><td colSpan="5" className="muted">No consent records.</td></tr>}
          {history.map((c) => (
            <tr key={c.id}>
              <td>{c.consent_version}</td><td>{c.status}</td><td>{c.consented_at || "-"}</td>
              <td>{c.withdrawn_at || "-"}</td><td>{c.retention_until || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Students({ user }) {
  const isAdmin = user.role === "admin";   // only hides buttons; the backend enforces the role
  const [students, setStudents] = useState([]);
  const [error, setError] = useState("");
  const [openId, setOpenId] = useState(null);
  const [enrolId, setEnrolId] = useState(null);   // student whose face enrolment panel is open
  const [code, setCode] = useState("");
  const [name, setName] = useState("");

  const load = useCallback(() => {
    api("/students").then((d) => setStudents(d.students)).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function add(e) {
    e.preventDefault();
    setError("");
    try {
      await api("/students", { method: "POST", body: { student_code: code, display_name: name } });
      setCode("");
      setName("");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function toggleActive(s) {
    setError("");
    try {
      await api(`/students/${s.id}`, { method: "PATCH", body: { is_active: !s.is_active } });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  const open = students.find((s) => s.id === openId);
  const enrolling = students.find((s) => s.id === enrolId);

  return (
    <section>
      <h2>Students</h2>
      {error && <p className="error" role="alert">{error}</p>}
      {isAdmin && (
        <form className="inline card" onSubmit={add}>
          <label>Student code
            <input value={code} onChange={(e) => setCode(e.target.value)} maxLength={32} required />
          </label>
          <label>Name
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={100} required />
          </label>
          <button type="submit">Add student</button>
        </form>
      )}
      <table>
        <thead><tr><th>Code</th><th>Name</th><th>Active</th><th>Consent</th>{isAdmin && <th>Actions</th>}</tr></thead>
        <tbody>
          {students.length === 0 && <tr><td colSpan={isAdmin ? 5 : 4} className="muted">No students yet.</td></tr>}
          {students.map((s) => (
            <tr key={s.id}>
              <td>{s.student_code}</td>
              <td>{s.display_name}</td>
              <td>{s.is_active ? "yes" : "no"}</td>
              <td><span className={`badge ${STATUS_CLASS[s.consent_status] || "muted"}`}>{s.consent_status}</span></td>
              {isAdmin && (
                <td className="actions">
                  <button onClick={() => setOpenId(openId === s.id ? null : s.id)}>Consent</button>
                  <button onClick={() => setEnrolId(enrolId === s.id ? null : s.id)}>Enrol face</button>
                  <button onClick={() => toggleActive(s)}>{s.is_active ? "Deactivate" : "Activate"}</button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {isAdmin && open && <ConsentPanel student={open} onChanged={load} />}
      {isAdmin && enrolling && <EnrollPanel key={enrolling.id} student={enrolling} onChanged={load} />}
    </section>
  );
}