// Webcam check: getUserMedia on localhost. Video stays in the browser, nothing is sent anywhere.
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

function WebcamCheck() {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);

  async function start() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      videoRef.current.srcObject = stream;
      const track = stream.getVideoTracks()[0];
      const s = track.getSettings();
      setInfo({
        label: track.label,
        width: s.width,
        height: s.height,
        frameRate: s.frameRate,
      });
    } catch (e) {
      setError(`${e.name}: ${e.message}`);
    }
  }

  function stop() {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setInfo(null);
  }

  useEffect(() => stop, []); // release camera on unmount

  return (
    <div style={{ padding: 16, fontFamily: "sans-serif" }}>
      <h1>Webcam check</h1>
      <p>Secure context: {String(window.isSecureContext)}</p>
      <button onClick={start}>Start camera</button>{" "}
      <button onClick={stop}>Stop camera</button>
      <div>
        <video ref={videoRef} autoPlay playsInline muted
               style={{ width: 640, maxWidth: "100%", marginTop: 12, background: "#000" }} />
      </div>
      {info && (
        <pre>{`device: ${info.label}\nsize: ${info.width}x${info.height}\nframeRate: ${info.frameRate}`}</pre>
      )}
      {error && <pre style={{ color: "crimson" }}>{error}</pre>}
    </div>
  );
}

createRoot(document.getElementById("root")).render(<WebcamCheck />);