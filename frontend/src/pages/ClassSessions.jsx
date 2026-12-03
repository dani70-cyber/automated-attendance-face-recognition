import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

// Allowed moves, same as the backend (closed is final).
const NEXT = { scheduled: ["open", "closed"], open: ["closed"], closed: [] };
const LABEL = { open: "Open", closed: "Close" };

// The API stores UTC ("YYYY-MM-DDTHH:MM:SSZ"); the form uses local date and time.
const toUtc = (date, time) => new Date(`${date}T${time}`).toISOString().slice(0, 19) + "Z";
const showLocal = (utc) => new Date(utc).toLocaleString();

export default function ClassSessions({ user }) {
  const [courses, setCourses] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ course_id: "", date: "", start: "", end: "" });

  useEffect(() => {
    api("/courses").then((d) => setCourses(d.courses)).catch((e) => setError(e.message));
  }, []);

  const load = useCallback(() => {
    api(`/class-sessions${filter ? `?course_id=${filter}` : ""}`)
      .then((d) => setSessions(d.class_sessions))
      .catch((e) => setError(e.message));
  }, [filter]);
  useEffect(load, [load]);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function add(e) {
    e.preventDefault();
    setError("");
    const starts_at = toUtc(form.date, form.start);
    const ends_at = toUtc(form.date, form.end);
    if (ends_at <= starts_at) return setError("End time must be after start time.");
    try {
      await api("/class-sessions", {
        method: "POST",
        body: { course_id: Number(form.course_id), session_date: form.date, starts_at, ends_at },
      });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function changeStatus(s, status) {
    setError("");
    try {
      await api(`/class-sessions/${s.id}`, { method: "PATCH", body: { status } });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  // Teachers may change only their own sessions; admin any (usability only, backend decides).
  const canChange = (s) => user.role === "admin" || s.created_by === user.id;
  const activeCourses = courses.filter((c) => c.is_active);

  return (
    <section>
      <h2>Class sessions</h2>
      {error && <p className="error" role="alert">{error}</p>}
      <form className="inline card" onSubmit={add}>
        <label>Course
          <select value={form.course_id} onChange={set("course_id")} required>
            <option value="">Choose...</option>
            {activeCourses.map((c) => <option key={c.id} value={c.id}>{c.course_code} - {c.title}</option>)}
          </select>
        </label>
        <label>Date<input type="date" value={form.date} onChange={set("date")} required /></label>
        <label>Start<input type="time" value={form.start} onChange={set("start")} required /></label>
        <label>End<input type="time" value={form.end} onChange={set("end")} required /></label>
        <button type="submit">Create session</button>
      </form>

      <label className="filter">Show course
        <select value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All courses</option>
          {courses.map((c) => <option key={c.id} value={c.id}>{c.course_code}</option>)}
        </select>
      </label>

      <table>
        <thead><tr><th>Course</th><th>Date</th><th>Start</th><th>End</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>
          {sessions.length === 0 && <tr><td colSpan="6" className="muted">No class sessions.</td></tr>}
          {sessions.map((s) => (
            <tr key={s.id}>
              <td>{s.course_code}</td><td>{s.session_date}</td>
              <td>{showLocal(s.starts_at)}</td><td>{showLocal(s.ends_at)}</td>
              <td><span className={`badge ${s.status === "open" ? "ok" : s.status === "closed" ? "muted" : "warn"}`}>{s.status}</span></td>
              <td className="actions">
                {canChange(s) && NEXT[s.status].map((n) => (
                  <button key={n} onClick={() => changeStatus(s, n)}>{s.status === "scheduled" && n === "closed" ? "Cancel" : LABEL[n]}</button>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}