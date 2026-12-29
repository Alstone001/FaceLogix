# FaceLogix — Face Recognition Attendance System

A Flask web application for automated attendance tracking using real-time face recognition (`MTCNN` + `InceptionResnetV1` via `facenet-pytorch`) and OpenCV.

## Features
- Live webcam feed with real-time face detection and recognition
- Frame stability filtering and confidence thresholds to reduce false matches
- Attendance logging to CSV (`DD-MM-YYYY`, 12-hour `AM/PM`)
- Web dashboard with weekly statistics, recent activity, full logs, and CSV export
- Student registration by uploading a reference photo into `dataset/`
- Session-based login protection

## Project Structure
```text
FaceLogix/
├── app.py                  # Flask server & REST API endpoints
├── face_recognition.py     # MTCNN detection, FaceNet embeddings, CSV logging
├── requirements.txt        # Python dependencies
├── static/
│   ├── css/style.css
│   └── js/app.js
├── templates/
│   ├── index.html          # Main dashboard UI
│   └── login.html          # Login page
├── dataset/                # (gitignored) Reference face images (<Name>.jpg)
└── attendance.csv          # (gitignored) Generated attendance log
```

## Setup & Run
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. (Optional) Place reference face images in `dataset/` named as `<StudentName>.jpg` (or register them through the web UI).
3. Start the server:
   ```bash
   python app.py
   ```
4. Open `http://localhost:5000` in your browser.

> **Security Note:** Before deploying or sharing publicly, update the login credentials in `app.py` and replace `app.secret_key` with a persistent environment variable.
