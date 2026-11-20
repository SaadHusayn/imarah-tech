# Setup: run the face attendance code from a fresh clone

Windows, PowerShell. Tested by Ayaan on Python 3.14.0 only; other Python versions are not verified. This repo keeps models, photos and databases out of git, so a clone needs steps 3 and 4 below.

## 1. Clone and create the environment

```powershell
git clone https://github.com/ayanmoeen321-gif/face-attendance.git
cd face-attendance
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell refuses to run the activate script, run `Set-ExecutionPolicy -Scope Process Bypass` and activate again. Your prompt should start with `(.venv)`.

## 2. Fix OpenCV (needed after every fresh install)

Installing `insightface` pulls in the full `opencv-python` 5.x, which overwrites the pinned 4.x in the same `cv2` folder. Check:

```powershell
python -c "import cv2; print(cv2.__version__)"
```

It must print `4.14.0`. If it prints 5.x, or `pip list` shows both `opencv-python` and `opencv-python-headless`, run:

```powershell
pip uninstall -y opencv-python opencv-python-headless
pip install opencv-python==4.14.0.94
```

Use `opencv-python` (not headless) if you want the live webcam window in step 6. For tests only, `opencv-python-headless==4.14.0.94` also works. Install only one of the two.

## 3. Get the models (not in git)

Put these two files in the `models\` folder (create it) next to this file. Ask Ayaan for them:

- `face_detection_yunet_2023mar.onnx`
- `face_recognition_sface_2021dec.onnx`

Then download the `buffalo_l` pack (about 275 MB, one time, needs internet). This puts it where the code looks by default:

```powershell
python -c "from insightface.app import FaceAnalysis; FaceAnalysis(name='buffalo_l', root='models/insightface', providers=['CPUExecutionProvider'])"
```

To keep it somewhere else (for example another drive), set `INSIGHTFACE_HOME` to a folder that contains `models\buffalo_l`, in every new PowerShell window:

```powershell
$env:INSIGHTFACE_HOME="D:\path\to\insightface"
```

`buffalo_l` weights are non-commercial research only. Keep the repo private.

## 4. Check the environment

```powershell
python scripts\check_env.py
```

It lists package versions, the OpenCV state and the model files, and ends with `environment looks complete`, or with a list of problems.

## 5. Run the tests

```powershell
python -m pytest -q
```

Expected: `83 passed` with the models in place. The `buffalo_l` tests are skipped, not failed, if the pack is missing. A `FutureWarning` from InsightFace is harmless. If you get import errors for `face_attendance`, tell Ayaan.

## 6. Run it on real images (optional)

**Smoke test, no webcam.** Put three photos in `data\samples\`: `a1.jpg` and `a2.jpg` of the same person, `b1.jpg` of a different person. Then:

```powershell
python scripts\smoke_service.py
```

It enrolls `a1` and `b1`, then checks that `a2` matches the first person, opens and closes a session, and that a blank image returns `no_face`. The databases are in memory; nothing is saved.

**Live webcam test.** Needs a webcam and the regular `opencv-python` (step 2). Click the video window before pressing keys:

```powershell
python scripts\live_test.py
```

Keys: `e` enroll the face in view (type a worker id in the console), `space` process one frame, `a` auto mode, `1`/`2` entry/exit mode, `d` switch detector size, `s` print sessions and anomalies, `q` quit. It uses in-memory databases and placeholder thresholds, so results are not calibrated.

## Not included

The HTTP API is not built yet. See `specs.md` for status and `api_contract.md` for the proposal.
