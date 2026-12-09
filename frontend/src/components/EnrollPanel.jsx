import { useState } from "react";
import { ApiError, api } from "../api.js";
import CameraBox from "./CameraBox.jsx";
import { captureFrames, sleep, useCamera } from "../lib/camera.js";

const FRAMES = 8;          // backend accepts 3 to 10 and needs at least 3 usable
const INTERVAL_MS = 600;

// Admin only. The backend checks consent again, so this screen is just a convenience.
export default function EnrollPanel({ student, onChanged }) {
  const camera = useCamera();
  const [busy, setBusy] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function enrol() {
    setError(""); setMessage(""); setBusy(true);
    try {
      setPrompt("Look at the camera. Move your head a little between photos.");
      await sleep(1500);
      const frames = await captureFrames(camera.videoRef.current, { count: FRAMES, intervalMs: INTERVAL_MS });
      setPrompt("Saving...");
      const form = new FormData();
      frames.forEach((b, i) => form.append("frames", b, `frame${i}.jpg`));
      const out = await api(`/students/${student.id}/enrollment`, { method: "POST", body: form });
      setMessage(`Enrolled: ${out.stored} templates stored, ${out.rejected} photos rejected. Photos are not kept.`);
      onChanged();
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) {
        setError(`Only ${e.data?.accepted ?? 0} usable photos (need 3). Use even light, face the camera, stay in frame.`);
      } else {
        setError(e.message);
      }
    } finally {
      setPrompt(""); setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h3>Enrol face for {student.display_name}</h3>
      <p className="muted">Only a face template is stored (encrypted). Photos and video are not saved.</p>
      {student.consent_status !== "granted" && <p className="error">Grant consent first.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {message && <p><span className="badge ok">done</span> {message}</p>}
      <CameraBox camera={camera} prompt={prompt} busy={busy} />
      <button type="button" onClick={enrol} disabled={busy || !camera.active || student.consent_status !== "granted"}>
        {busy ? "Capturing..." : `Capture ${FRAMES} photos and enrol`}
      </button>
    </div>
  );
}
