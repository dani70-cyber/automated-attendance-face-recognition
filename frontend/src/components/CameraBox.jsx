// Live preview with start/stop. The preview is mirrored like a selfie camera (easier to aim),
// but captureFrames() reads the unmirrored video, so what the server sees is not mirrored.
export default function CameraBox({ camera, prompt, busy = false }) {
  const { videoRef, active, error, start, stop } = camera;
  return (
    <div className="camera">
      {error && <p className="error" role="alert">{error}</p>}
      <div className="camera-frame">
        <video ref={videoRef} autoPlay playsInline muted className="camera-video" />
        {prompt && <div className="camera-prompt" aria-live="polite">{prompt}</div>}
      </div>
      <div className="actions">
        {!active
          ? <button type="button" onClick={start}>Start camera</button>
          : <button type="button" onClick={stop} disabled={busy}>Stop camera</button>}
      </div>
    </div>
  );
}
