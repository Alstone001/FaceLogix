import cv2
import torch
import numpy as np
import csv
from datetime import datetime
from PIL import Image
from scipy.spatial.distance import cosine
from facenet_pytorch import MTCNN, InceptionResnetV1
import os
import time

print("Loading models...")
# keep_all=True detects multiple faces; min_face_size filters tiny blobs
mtcnn = MTCNN(keep_all=True, min_face_size=80)
facenet = InceptionResnetV1(pretrained='vggface2').eval()
print("Models loaded successfully")

DATASET_FOLDER = "dataset"
known_face_embeddings = []
known_face_names = []

camera_active = False

# Set to track marked users per session
marked_names = set()

# ── Strict Recognition Settings ──────────────────────────────────────────
# Only accept a match if cosine similarity is above this value.
# Higher = stricter. 0.65 works well for FaceNet + VGGFace2.
SIMILARITY_THRESHOLD = 0.65

# MTCNN detection confidence: discard detections below this value
DETECTION_CONFIDENCE = 0.95

# Number of consecutive frames the same identity must appear before
# attendance is marked or label is shown (prevents flicker/false matches)
STABILITY_FRAMES_REQUIRED = 2

# Minimum face bounding-box size in pixels (width or height)
MIN_FACE_SIZE = 80

# ─────────────────────────────────────────────────────────────────────────

# Tracks how many consecutive frames each face_id has been detected as a
# particular name.  Key = approximate face position bucket, Value = (name, count)
frame_stability = {}


def reload_dataset():
    global known_face_embeddings, known_face_names
    known_face_embeddings = []
    known_face_names = []

    if not os.path.exists(DATASET_FOLDER):
        os.makedirs(DATASET_FOLDER)

    print("Loading student images...")
    for file in os.listdir(DATASET_FOLDER):
        if file.lower().endswith((".jpg", ".jpeg", ".png")):
            name = file.split('.')[0]
            path = os.path.join(DATASET_FOLDER, file)
            try:
                img = Image.open(path).convert("RGB")
                face = mtcnn(img)
                if face is not None:
                    if face.dim() == 3:
                        face = face.unsqueeze(0)
                    embedding = facenet(face).detach().numpy()[0]
                    known_face_embeddings.append(embedding)
                    known_face_names.append(name)
                    print(f"  ✓ {name} loaded successfully")
                else:
                    print(f"  ✗ No face found in {file}")
            except Exception as e:
                print(f"  ✗ Error loading {file}: {e}")


# Load dataset at startup
reload_dataset()


def mark_attendance(name):
    """Write one attendance row to CSV."""
    now = datetime.now()

    # Write to CSV in append mode
    file_exists = os.path.isfile("attendance.csv")
    with open("attendance.csv", "a", newline="") as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["Name", "Date", "Time"])   # Header only once
        writer.writerow([
            name,
            now.strftime("%d-%m-%Y"),      # DD-MM-YYYY
            now.strftime("%I:%M:%S %p")    # 12-hour AM/PM
        ])
    print(f"Attendance marked: {name} @ {now.strftime('%I:%M:%S %p')}")


def generate_frames():
    global camera_active, frame_stability, marked_names
    cap = cv2.VideoCapture(0)

    while camera_active:
        success, frame = cap.read()
        if not success:
            break

        # Resize frame to improve processing speed
        frame = cv2.resize(frame, (640, 480))

        # ── Brightness boost for low-light conditions ─────────────────
        frame = cv2.convertScaleAbs(frame, alpha=1.5, beta=30)

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb_frame)

        # Detect faces and their confidence scores
        faces, probs = mtcnn.detect(img)
        
        if faces is None:
            face_tensors = None
        else:
            # Extract face tensors directly from bounding boxes to save time
            face_tensors = mtcnn.extract(img, faces, save_path=None)
            
        if faces is None or face_tensors is None:
            # No faces — reset stability counters so stale data is cleared
            frame_stability = {}
            ret, buffer = cv2.imencode('.jpg', frame)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            continue

        # Normalise face_tensors to a plain list
        if not isinstance(face_tensors, list):
            if face_tensors.dim() == 4:
                face_tensors = [face_tensors[i] for i in range(face_tensors.shape[0])]
            else:
                face_tensors = [face_tensors]

        for idx, (face_tensor, box) in enumerate(zip(face_tensors, faces)):
            if face_tensor is None:
                continue

            x1, y1, x2, y2 = map(int, box)
            face_w = x2 - x1
            face_h = y2 - y1

            # ── Filter 1: Ignore very small detections ─────────────────
            if face_w < MIN_FACE_SIZE or face_h < MIN_FACE_SIZE:
                continue

            # ── Filter 2: Ignore low-confidence MTCNN detections ───────
            detection_conf = probs[idx] if probs is not None else 1.0
            if detection_conf is None or detection_conf < DETECTION_CONFIDENCE:
                continue

            # ── Compute FaceNet embedding ──────────────────────────────
            if face_tensor.dim() == 3:
                face_tensor = face_tensor.unsqueeze(0)
            embedding = facenet(face_tensor).detach().numpy()[0]

            # ── Compare against all known embeddings ───────────────────
            name = "Unknown"
            max_similarity = -1

            if len(known_face_embeddings) > 0:
                similarities = [1 - cosine(embedding, known) for known in known_face_embeddings]
                max_similarity = max(similarities)
                best_idx = similarities.index(max_similarity)

                # Only accept if similarity is above the strict threshold
                if max_similarity > SIMILARITY_THRESHOLD:
                    name = known_face_names[best_idx]

            # ── Frame Stability Check ──────────────────────────────────
            # Use a grid-bucketed key based on face centre position so the
            # same physical face has a consistent key across frames.
            cx = (x1 + x2) // 2 // 80   # bucket width ~80 px
            cy = (y1 + y2) // 2 // 80
            stability_key = (cx, cy)

            prev_name, count = frame_stability.get(stability_key, ("", 0))

            if name == prev_name:
                count += 1
            else:
                # Identity changed → reset counter for this position
                count = 1

            frame_stability[stability_key] = (name, count)

            # Only act (draw confirmed label / mark attendance) once stable
            if count >= STABILITY_FRAMES_REQUIRED:
                if name != "Unknown":
                    # ── Known person confirmed ─────────────────────────
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(frame, name, (x1, y1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                    
                    if name not in marked_names:
                        mark_attendance(name)
                        marked_names.add(name)
                else:
                    # ── Unknown person confirmed ───────────────────────
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                    cv2.putText(frame, "Unknown", (x1, y1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

            else:
                # Still accumulating frames → draw a grey "verifying" box
                cv2.rectangle(frame, (x1, y1), (x2, y2), (128, 128, 128), 1)
                cv2.putText(frame, "Verifying...", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1)

        ret, buffer = cv2.imencode('.jpg', frame)
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

    cap.release()
