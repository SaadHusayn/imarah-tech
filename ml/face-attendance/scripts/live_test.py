"""Live webcam test (dev tool). In-memory databases, placeholder thresholds.

Keys (click the video window first):
  e      enroll the face in view (asks for a worker id in this console)
  space  process one frame now
  a      toggle auto mode (process continuously, shows speed)
  1 / 2  entry mode / exit mode
  d      switch detector size 320 <-> 640
  s      print sessions and anomalies in this console
  q      quit
"""
import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from face_attendance.attendance import AttendanceStore  # noqa: E402
from face_attendance.enrollment_store import EnrollmentStore  # noqa: E402
from face_attendance.insightface_engine import InsightFaceEngine  # noqa: E402
from face_attendance.service import FaceAttendanceService  # noqa: E402


def put(img, text, y, color=(255, 255, 255)):
    cv2.putText(img, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
    cv2.putText(img, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--det-size", type=int, default=320, choices=[320, 640])
    args = ap.parse_args()

    engine = InsightFaceEngine(det_size=args.det_size, det_thresh=0.5)
    enrollment = EnrollmentStore(":memory:")
    attendance = AttendanceStore(":memory:", cooldown_seconds=30)
    service = FaceAttendanceService(
        engine, engine.model_name, enrollment, attendance,
        match_threshold=0.4, unknown_threshold=0.2, margin=0.1,
        confirm_frames=3, confirm_window_seconds=5.0,
    )

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise SystemExit(f"cannot open camera {args.camera}")

    mode, auto, det = "entry", False, args.det_size
    last_line = "ready - press e to enroll, space to process"
    last_color = (255, 255, 255)
    times = []

    def process(frame):
        nonlocal last_line, last_color
        t0 = time.perf_counter()
        r = service.process(frame, mode, datetime.now(timezone.utc))
        ms = (time.perf_counter() - t0) * 1000
        times.append(ms)
        score = "" if r.score is None else f" score {r.score:.3f}"
        who = "" if r.worker_id is None else f" worker {r.worker_id}"
        act = "" if r.attendance_action is None else f" [{r.attendance_action}]"
        last_line = f"{r.outcome}{who}{score}{act}  ({ms:.0f} ms)"
        last_color = (0, 255, 0) if r.outcome == "matched" else (0, 0, 255)
        print(f"{mode} det{det}: {last_line}" + (f"  ALERT: {r.alert}" if r.alert else ""))

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("camera read failed")
                break
            view = frame.copy()
            put(view, f"mode: {mode}   det_size: {det}   auto: {'ON' if auto else 'off'}"
                      f"   enrolled workers: {len(enrollment.worker_ids())}", 20)
            put(view, last_line, 44, last_color)
            if times:
                recent = times[-10:]
                put(view, f"avg of last {len(recent)}: {sum(recent) / len(recent):.0f} ms", 68)
            cv2.imshow("live test", view)
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                break
            elif key == ord("1"):
                mode = "entry"
            elif key == ord("2"):
                mode = "exit"
            elif key == ord("a"):
                auto = not auto
            elif key == ord("d"):
                det = 640 if det == 320 else 320
                engine._app.prepare(ctx_id=-1, det_size=(det, det), det_thresh=0.5)
                print(f"detector size now {det}")
            elif key == ord("e"):
                name = input("worker id to enroll this face as (blank = cancel): ").strip()
                if name:
                    r = service.enroll(name, frame.copy())
                    print(f"enroll {name}: {r}")
                    last_line = f"enroll {name}: ok={r.ok} {r.reason or ''} templates={r.template_count}"
                    last_color = (0, 255, 0) if r.ok else (0, 0, 255)
            elif key == ord("s"):
                print("sessions:")
                for row in attendance.sessions():
                    print(" ", row)
                print("anomalies:", attendance.anomalies())
            elif key == ord(" ") or auto:
                process(frame.copy())
    finally:
        cap.release()
        cv2.destroyAllWindows()
        if times:
            ordered = sorted(times)
            print(f"\nprocessed {len(times)} frames: median {ordered[len(ordered) // 2]:.0f} ms, "
                  f"max {ordered[-1]:.0f} ms (first frame includes warm-up)")


if __name__ == "__main__":
    main()
