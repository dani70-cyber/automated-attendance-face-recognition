import { useEffect, useState } from "react";
import { ApiError, api } from "../api.js";
import CameraBox from "../components/CameraBox.jsx";
import { captureFrames, sleep, useCamera } from "../lib/camera.js";

const FRAMES = 32;         // about 4 seconds; backend accepts 5 to 60
const INTERVAL_MS = 125;

// Plain-language text for each backend reason code.
const REJECT_TEXT = {
  multiple_faces: "More than one face was seen. One person at a time.",
  face_lost: "The face left the picture. Keep your face in view the whole time.",
  no_frontal_start: "Start by looking straight at the camera.",
  no_turn: "No head turn was seen. Turn a bit further.",
  wrong_direction: "Turned the wrong way.",
  not_enough_frontal_frames: "Not enough clear frames looking at the camera.",
  unknown: "Face not recognised. Not marked.",
  bad_frame_count: "Camera frames were incomplete. Try again.",
};
const REVIEW_TEXT = {
  identity_conflict: "Could match more than one student. Sent for review, not marked.",
  no_majority: "The match was not clear enough. Sent for review, not marked.",
};

export default function Attendance({ user }) {
  const camera = useCamera();
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState("");
  const [phase, setPhase] = useState("idle");   // idle | straight | turn | sending
  const [direction, setDirection] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  // Only open sessions the user may use (admin any, teacher own). The backend checks this again.
  useEffect(() => {
    api("/class-sessions").then((d) => {
      const mine = d.class_sessions.filter((s) => s.status === "open" && (user.role === "admin" || s.created_by === user.id));
      setSessions(mine);
      if (mine.length === 1) setSessionId(String(mine[0].id));
    }).catch((e) => setError(e.message));
  }, [user]);

  async function checkIn() {
    setError(""); setResult(null);
    setPhase("starting");                      // lock the button now: a double click would issue two challenges
    try {
      // 1. Server issues a single-use challenge that expires in 30 s.
      const ch = await api(`/class-sessions/${sessionId}/challenge`, { method: "POST" });
      setDirection(ch.direction);
      setPhase("straight");
      await sleep(1500);                       // time to look straight at the camera
      // 2. Record while the person turns, then looks back at the camera.
      setPhase("turn");
      const frames = await captureFrames(camera.videoRef.current, { count: FRAMES, intervalMs: INTERVAL_MS });
      // 3. Send the frames with the challenge id.
      setPhase("sending");
      const form = new FormData();
      form.append("challenge_id", ch.challenge_id);
      frames.forEach((b, i) => form.append("frames", b, `frame${i}.jpg`));
      setResult(await api(`/class-sessions/${sessionId}/attendance`, { method: "POST", body: form }));
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && e.data?.result === "duplicate") setResult(e.data);
      else setError(e.message);
    } finally {
      setPhase("idle");
    }
  }

  const prompt = {
    straight: "Look straight at the camera",
    turn: `Turn your head slowly to YOUR ${direction}, then look back at the camera`,
    sending: "Checking...",
  }[phase] || "";

  let outcome = null;
  if (result) {
    if (result.result === "mark") {
      outcome = <p><span className="badge ok">present</span> {result.student.display_name} ({result.student.student_code})</p>;
    } else if (result.result === "duplicate") {
      outcome = <p><span className="badge warn">already marked</span> This student is already present in this session.</p>;
    } else if (result.result === "review") {
      outcome = <p><span className="badge warn">review</span> {REVIEW_TEXT[result.reason] || "Sent for review."}</p>;
    } else {
      outcome = <p><span className="badge bad">not marked</span> {REJECT_TEXT[result.reason] || "Rejected."}</p>;
    }
  }

  return (
    <section>
      <h2>Take attendance</h2>
      {error && <p className="error" role="alert">{error}</p>}
      <label className="filter">Class session (open only)
        {sessionId && <a href={`/api/class-sessions/${sessionId}/attendance.csv`} download>Export CSV</a>}
        <select value={sessionId} onChange={(e) => setSessionId(e.target.value)} disabled={phase !== "idle"}>
          <option value="">Choose...</option>
          {sessions.map((s) => <option key={s.id} value={s.id}>{s.course_code} - {s.session_date}</option>)}
        </select>
      </label>
      {sessions.length === 0 && <p className="muted">No open sessions. Open one in Class sessions first.</p>}
      <p className="muted">Check in one student at a time. Only that student should be in front of the camera.</p>
      <CameraBox camera={camera} prompt={prompt} busy={phase !== "idle"} />
      <button type="button" onClick={checkIn} disabled={phase !== "idle" || !camera.active || !sessionId}>
        {phase === "idle" ? "Check in" : "Working..."}
      </button>
      {outcome && <div className="panel result">{outcome}</div>}
    </section>
  );
}
