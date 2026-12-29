"""
Backend API Server - FaceLogix Attendance System
Run: python app.py
Serves REST API on http://localhost:5000
Frontend can be opened separately as index.html
"""

from flask import Flask, Response, jsonify, request, send_from_directory, session, redirect, url_for, send_file, render_template
from flask_cors import CORS
import os
import csv
from datetime import datetime, timedelta
import face_recognition as fr

app = Flask(__name__)
app.secret_key = os.urandom(24) # Random key ensures sessions reset when the server restarts
CORS(app)  # Allow cross-origin requests from the standalone frontend

@app.route('/')
def serve_index():
    if not session.get('logged_in'):
        return redirect('/login')
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        password = data.get('password')
        if username == 'admin' and password == 'admin123':
            session['logged_in'] = True
            return jsonify({"status": "success"})
        return jsonify({"error": "Invalid credentials"}), 401
    return render_template('login.html')

@app.route('/logout', methods=['GET', 'POST'])
def logout():
    session.clear()
    return redirect('/login')

@app.route('/api/download', methods=['GET'])
def download_attendance():
    if not session.get('logged_in'):
        return "Unauthorized", 401
    if not os.path.exists('attendance.csv'):
        return "No attendance file found.", 404
    return send_file('attendance.csv', as_attachment=True)


# ──────────────────────────────────────────────
# Camera Endpoints
# ──────────────────────────────────────────────

@app.route('/api/camera/start', methods=['POST'])
def start_camera():
    fr.marked_names.clear()
    fr.frame_stability.clear()
    fr.camera_active = True
    return jsonify({"status": "started"})


@app.route('/api/camera/stop', methods=['POST'])
def stop_camera():
    fr.camera_active = False
    return jsonify({"status": "stopped"})


@app.route('/api/camera/status', methods=['GET'])
def camera_status():
    return jsonify({"active": fr.camera_active})


@app.route('/video_feed')
def video_feed():
    if not fr.camera_active:
        return 'Camera is off', 400
    return Response(fr.generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


# ──────────────────────────────────────────────
# Attendance Endpoints
# ──────────────────────────────────────────────

@app.route('/api/attendance', methods=['GET'])
def get_attendance():
    records = []
    if os.path.isfile("attendance.csv"):
        with open("attendance.csv", "r") as file:
            reader = csv.reader(file)
            next(reader, None)  # skip header
            for row in reader:
                if len(row) >= 3:
                    records.append({"Name": row[0], "Date": row[1], "Time": row[2]})
    return jsonify(records[::-1][:10])  # newest 10 first

@app.route('/api/all-attendance', methods=['GET'])
def get_all_attendance():
    records = []
    if os.path.isfile("attendance.csv"):
        with open("attendance.csv", "r") as file:
            reader = csv.reader(file)
            next(reader, None)  # skip header
            for row in reader:
                if len(row) >= 3:
                    records.append({"Name": row[0], "Date": row[1], "Time": row[2]})
    return jsonify(records[::-1])  # newest first
@app.route('/api/dashboard', methods=['GET'])
def get_dashboard():
    last_person = "-"
    now = datetime.now()
    today_str = now.strftime("%d-%m-%Y")  # Match new DD-MM-YYYY format in CSV
    
    # Calculate current week's dates
    start_of_week = now - timedelta(days=now.weekday())
    week_dates = [(start_of_week + timedelta(days=i)).strftime("%d-%m-%Y") for i in range(7)]
    days_map = {date: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i] for i, date in enumerate(week_dates)}
    
    weekly_unique_users = {day: set() for day in days_map.values()}
    today_unique = set()
    today_counts_per_person = {}
    
    if os.path.isfile("attendance.csv"):
        with open("attendance.csv", "r") as file:
            reader = csv.reader(file)
            next(reader, None)
            for row in reader:
                if len(row) >= 3:
                    name, date_str = row[0], row[1]
                    
                    if date_str in days_map:
                        weekly_unique_users[days_map[date_str]].add(name)
                        
                    if date_str == today_str:
                        today_unique.add(name)
                        today_counts_per_person[name] = today_counts_per_person.get(name, 0) + 1
                    
                    last_person = name
                    
    weekly_data = {day: len(users) for day, users in weekly_unique_users.items()}
    unique_users_today = len(today_unique)
    last_person_today_count = today_counts_per_person.get(last_person, 0) if last_person != "-" else 0
    
    total_registered = 0
    if os.path.exists(fr.DATASET_FOLDER):
        total_registered = len([f for f in os.listdir(fr.DATASET_FOLDER) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
        
    attendance_rate = 0
    if total_registered > 0:
        attendance_rate = (unique_users_today / total_registered) * 100
                    
    return jsonify({
        "last_person_today_count": last_person_today_count,
        "last_person": last_person,
        "weekly_data": weekly_data,
        "total_registered": total_registered,
        "attendance_rate": round(attendance_rate, 1)
    })


# ──────────────────────────────────────────────
# Student Registration Endpoint
# ──────────────────────────────────────────────

@app.route('/api/register', methods=['POST'])
def register_student():
    if 'image' not in request.files or 'name' not in request.form:
        return jsonify({"error": "Missing name or image"}), 400

    file = request.files['image']
    name = request.form['name'].strip()

    if file.filename == '' or not name:
        return jsonify({"error": "Invalid name or file"}), 400

    ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'jpg'
    filename = f"{name}.{ext}"
    filepath = os.path.join(fr.DATASET_FOLDER, filename)

    if not os.path.exists(fr.DATASET_FOLDER):
        os.makedirs(fr.DATASET_FOLDER)

    file.save(filepath)
    fr.reload_dataset()

    return jsonify({"status": "success", "message": f"{name} registered successfully."})


# ──────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────

if __name__ == '__main__':
    print("=" * 50)
    print("  FaceLogix Backend API running on port 5000")
    print("  Open http://localhost:5000 in your browser")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=False)
