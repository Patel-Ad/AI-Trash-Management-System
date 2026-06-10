"""
cv_engine/detector.py — YOLOv11 trash detection engine
Python 3.14 | ultralytics 8.3 | opencv-python

Each camera agent runs an instance of TrashDetector and streams
detection events to the central API server via HTTP POST / WebSocket.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import httpx
import numpy as np
from PIL import Image
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# ─── Trash label mapping ───────────────────────────────────
# Map COCO / custom class names → our event_type
TRASH_LABELS: dict[str, str] = {
    "bottle": "trash",
    "cup": "trash",
    "can": "trash",
    "bag": "littering",
    "plastic_bag": "littering",
    "paper": "trash",
    "food_wrapper": "littering",
    "cigarette": "littering",
    "cardboard": "trash",
    "garbage_bag": "illegal_dumping",
    "bin_overflow": "bin_overflow",
}

SEVERITY_MAP: dict[str, str] = {
    "bin_overflow": "critical",
    "illegal_dumping": "high",
    "littering": "high",
    "trash": "medium",
}


@dataclass
class DetectionResult:
    camera_id: int
    cam_code: str
    event_type: str
    confidence: float
    label: str
    bbox_x: float
    bbox_y: float
    bbox_w: float
    bbox_h: float
    severity: str
    frame_b64: str  # base64 JPEG of the annotated frame
    detected_at: str  # ISO-8601 UTC
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class TrashDetector:
    """
    Wraps a YOLOv11 model for real-time trash detection.

    Usage:
        detector = TrashDetector(
            camera_id=1,
            cam_code="CAM-01",
            source="rtsp://192.168.1.101/stream",
            api_url="http://localhost:8000",
            api_key="YOUR_API_KEY",
        )
        asyncio.run(detector.run())
    """

    def __init__(
            self,
            camera_id: int,
            cam_code: str,
            source: str | int,
            api_url: str,
            api_key: str,
            model_path: str = "models/trash_yolov11.pt",
            confidence_threshold: float = 0.60,
            frame_skip: int = 5,  # process every Nth frame
            snapshot_dir: str = "snapshots",
    ) -> None:
        self.camera_id = camera_id
        self.cam_code = cam_code
        self.source = source
        self.api_url = api_url.rstrip("/")
        self.api_key = api_key
        self.confidence_threshold = confidence_threshold
        self.frame_skip = frame_skip
        self.snapshot_dir = Path(snapshot_dir)
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Loading YOLO model from %s …", model_path)
        self.model = YOLO(model_path)
        logger.info("Model loaded. Classes: %s", list(self.model.names.values())[:10])

        self._frame_count = 0
        self._last_event_ts: float = 0.0
        self._event_cooldown = 3.0  # seconds between events per camera

    # ── Internal helpers ───────────────────────────────────

    def _frame_to_b64(self, frame: np.ndarray) -> str:
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return base64.b64encode(buf).decode()

    def _save_snapshot(self, frame: np.ndarray, label: str) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        fname = self.snapshot_dir / f"{self.cam_code}_{label}_{ts}.jpg"
        cv2.imwrite(str(fname), frame)
        return str(fname)

    def _classify_severity(self, label: str, confidence: float) -> str:
        base = SEVERITY_MAP.get(label, "low")
        if confidence >= 0.95 and base in ("medium", "high"):
            return "critical" if base == "high" else "high"
        return base

    def _detect_frame(self, frame: np.ndarray) -> list[DetectionResult]:
        results = self.model(frame, verbose=False, conf=self.confidence_threshold)
        detections: list[DetectionResult] = []
        h, w = frame.shape[:2]

        for result in results:
            for box in result.boxes:
                cls_name = self.model.names[int(box.cls[0])].lower()
                if cls_name not in TRASH_LABELS:
                    continue

                conf = float(box.conf[0])
                event_type = TRASH_LABELS[cls_name]
                severity = self._classify_severity(event_type, conf)

                # Normalised bounding box
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                bx = x1 / w;
                by = y1 / h
                bw = (x2 - x1) / w;
                bh = (y2 - y1) / h

                # Annotate frame
                annotated = result.plot()
                snap_path = self._save_snapshot(annotated, cls_name)

                detections.append(DetectionResult(
                    camera_id=self.camera_id,
                    cam_code=self.cam_code,
                    event_type=event_type,
                    confidence=round(conf, 4),
                    label=cls_name,
                    bbox_x=round(bx, 4), bbox_y=round(by, 4),
                    bbox_w=round(bw, 4), bbox_h=round(bh, 4),
                    severity=severity,
                    frame_b64=self._frame_to_b64(annotated),
                    detected_at=datetime.now(timezone.utc).isoformat(),
                ))

        return detections

    # ── API push ───────────────────────────────────────────

    async def _push_event(self, event: DetectionResult, client: httpx.AsyncClient) -> None:
        try:
            resp = await client.post(
                f"{self.api_url}/api/v1/events/",
                json=event.to_dict(),
                headers={"X-API-Key": self.api_key},
                timeout=10.0,
            )
            resp.raise_for_status()
            logger.info("[%s] Event pushed → %s (conf=%.2f)", self.cam_code, event.event_type, event.confidence)
        except Exception as exc:
            logger.error("[%s] Failed to push event: %s", self.cam_code, exc)

    # ── Main loop ──────────────────────────────────────────

    async def run(self) -> None:
        logger.info("[%s] Opening stream: %s", self.cam_code, self.source)
        cap = cv2.VideoCapture(self.source)

        if not cap.isOpened():
            raise RuntimeError(f"Cannot open stream: {self.source}")

        async with httpx.AsyncClient() as client:
            # Register / ping camera
            await self._ping_camera(client)

            loop = asyncio.get_event_loop()
            try:
                while True:
                    ret, frame = cap.read()
                    if not ret:
                        logger.warning("[%s] Stream ended or frame lost.", self.cam_code)
                        await asyncio.sleep(2)
                        cap.release()
                        cap = cv2.VideoCapture(self.source)
                        continue

                    self._frame_count += 1
                    if self._frame_count % self.frame_skip != 0:
                        await asyncio.sleep(0)
                        continue

                    now = time.monotonic()
                    if now - self._last_event_ts < self._event_cooldown:
                        await asyncio.sleep(0)
                        continue

                    # Run inference in thread pool to avoid blocking the event loop
                    detections = await loop.run_in_executor(
                        None, self._detect_frame, frame
                    )

                    if detections:
                        self._last_event_ts = now
                        for det in detections:
                            await self._push_event(det, client)

                    await asyncio.sleep(0)

            finally:
                cap.release()

    async def _ping_camera(self, client: httpx.AsyncClient) -> None:
        try:
            await client.patch(
                f"{self.api_url}/api/v1/cameras/{self.camera_id}/ping",
                headers={"X-API-Key": self.api_key},
                timeout=5.0,
            )
        except Exception as exc:
            logger.warning("Camera ping failed: %s", exc)


# ─── Entry-point (camera agent) ───────────────────────────

def main() -> None:
    import argparse
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    parser = argparse.ArgumentParser(description="Trash Detection Camera Agent")
    parser.add_argument("--camera-id", type=int, required=True)
    parser.add_argument("--cam-code", type=str, required=True)
    parser.add_argument("--source", type=str, default="0",
                        help="Video source: RTSP URL, file path, or 0 for webcam")
    parser.add_argument("--api-url", type=str, default=os.getenv("API_URL", "http://localhost:8000"))
    parser.add_argument("--api-key", type=str, default=os.getenv("API_KEY", ""))
    parser.add_argument("--model", type=str, default="models/trash_yolov11.pt")
    parser.add_argument("--confidence", type=float, default=0.60)
    parser.add_argument("--frame-skip", type=int, default=5)
    args = parser.parse_args()

    source = int(args.source) if args.source.isdigit() else args.source

    detector = TrashDetector(
        camera_id=args.camera_id,
        cam_code=args.cam_code,
        source=source,
        api_url=args.api_url,
        api_key=args.api_key,
        model_path=args.model,
        confidence_threshold=args.confidence,
        frame_skip=args.frame_skip,
    )
    asyncio.run(detector.run())


if __name__ == "__main__":
    main()