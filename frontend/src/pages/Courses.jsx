import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

export default function Courses({ user }) {
  const isAdmin = user.role === "admin";   // usability only; the backend decides
  const [courses, setCourses] = useState([]);
  const [error, setError] = useState("");
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");

  const load = useCallback(() => {
    api("/courses").then((d) => setCourses(d.courses)).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function add(e) {
    e.preventDefault();
    setError("");
    try {
      await api("/courses", { method: "POST", body: { course_code: code, title } });
      setCode("");
      setTitle("");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function toggleActive(c) {
    setError("");
    try {
      await api(`/courses/${c.id}`, { method: "PATCH", body: { is_active: !c.is_active } });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section>
      <h2>Courses</h2>
      {error && <p className="error" role="alert">{error}</p>}
      {isAdmin && (
        <form className="inline card" onSubmit={add}>
          <label>Course code
            <input value={code} onChange={(e) => setCode(e.target.value)} maxLength={32} required />
          </label>
          <label>Title
            <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} required />
          </label>
          <button type="submit">Add course</button>
        </form>
      )}
      <table>
        <thead><tr><th>Code</th><th>Title</th><th>Active</th>{isAdmin && <th>Actions</th>}</tr></thead>
        <tbody>
          {courses.length === 0 && <tr><td colSpan={isAdmin ? 4 : 3} className="muted">No courses yet.</td></tr>}
          {courses.map((c) => (
            <tr key={c.id}>
              <td>{c.course_code}</td><td>{c.title}</td><td>{c.is_active ? "yes" : "no"}</td>
              {isAdmin && (
                <td className="actions">
                  <button onClick={() => toggleActive(c)}>{c.is_active ? "Deactivate" : "Activate"}</button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}