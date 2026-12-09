// Camera helpers: a hook that owns the webcam stream, and a function that grabs JPEG frames.
import { useCallback, useEffect, useRef, useState } from "react";

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function useCamera() {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [active, setActive] = useState(false);
  const [error, setError] = useState("");

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());   // release the camera light
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setActive(false);
  }, []);

  const start = useCallback(async () => {
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      videoRef.current.srcObject = stream;
      setActive(true);
    } catch (e) {
      setError(`Camera not available (${e.name}). Allow camera access and use localhost or HTTPS.`);
    }
  }, []);

  useEffect(() => stop, [stop]);   // leaving the page always releases the camera
  return { videoRef, active, error, start, stop };
}

// Grab `count` JPEG frames, one every `intervalMs`.
// Frames come from the raw video, so they are NOT mirrored (the CSS mirror only affects the preview).
// The backend wants unmirrored frames: its left/right is the person's own left/right.
export async function captureFrames(video, { count, intervalMs, maxSide = 640, quality = 0.8 }) {
  if (!video || video.readyState < 2 || !video.videoWidth) throw new Error("Camera is not ready yet.");
  const scale = Math.min(1, maxSide / Math.max(video.videoWidth, video.videoHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  const ctx = canvas.getContext("2d");

  const frames = [];
  const t0 = performance.now();
  for (let i = 0; i < count; i++) {
    const wait = t0 + i * intervalMs - performance.now();   // keep a steady rhythm even if encoding is slow
    if (wait > 0) await sleep(wait);
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((res) => canvas.toBlob(res, "image/jpeg", quality));
    if (!blob) throw new Error("Could not read a frame from the camera.");
    frames.push(blob);
  }
  return frames;
}
