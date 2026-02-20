from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import os
from werkzeug.utils import secure_filename
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail


app = Flask(__name__)
CORS(app)


# -----------------------
# CONFIG
# -----------------------

DB = "motorhub.db"
UPLOAD_FOLDER = "resumes"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

SENDGRID_API_KEY = os.environ.get("SENDGRID_API_KEY")
FROM_EMAIL = os.environ.get("FROM_EMAIL")


# -----------------------
# DATABASE INIT
# -----------------------


def init_db():
    conn = sqlite3.connect(DB)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            exp TEXT,
            skills TEXT,
            resume TEXT,
            status TEXT DEFAULT 'Processing',
            interview TEXT DEFAULT 'TBD'
        )
        """
    )

    conn.commit()
    conn.close()


init_db()


# -----------------------
# EMAIL FUNCTION
# -----------------------


def send_email(to_email, subject, content):
    if not SENDGRID_API_KEY or not FROM_EMAIL:
        print("Email configuration missing")
        return

    message = Mail(
        from_email=FROM_EMAIL,
        to_emails=to_email,
        subject=subject,
        plain_text_content=content,
    )

    try:
        sg = SendGridAPIClient(SENDGRID_API_KEY)
        sg.send(message)
    except Exception as error:
        print("Email error:", error)


# -----------------------
# REGISTER CANDIDATE
# -----------------------


@app.route("/register", methods=["POST"])
def register():
    name = request.form.get("name")
    email = request.form.get("email")
    exp = request.form.get("exp")
    skills = request.form.get("skills")
    file = request.files.get("resume")

    if not name or not email:
        return jsonify({"error": "Missing required fields"}), 400

    filename = None

    if file:
        filename = secure_filename(file.filename)
        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename,
        )
        file.save(filepath)

    conn = sqlite3.connect(DB)
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO candidates (name, email, exp, skills, resume)
        VALUES (?, ?, ?, ?, ?)
        """,
        (name, email, exp, skills, filename),
    )

    conn.commit()
    conn.close()

    email_text = (
        f"Hi {name}, your application has been "
        "received and is currently under review."
    )

    send_email(
        email,
        "Motor Hub Application Received",
        email_text,
    )

    return jsonify(
        {"message": "Application submitted successfully"}
    )


# -----------------------
# GET ALL CANDIDATES
# -----------------------


@app.route("/candidates", methods=["GET"])
def get_candidates():
    conn = sqlite3.connect(DB)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM candidates")
    rows = cursor.fetchall()

    conn.close()

    result = []

    for row in rows:
        result.append(
            {
                "id": row[0],
                "name": row[1],
                "email": row[2],
                "exp": row[3],
                "skills": row[4],
                "resume": row[5],
                "status": row[6],
                "interview": row[7],
            }
        )

    return jsonify(result)


# -----------------------
# UPDATE STATUS
# -----------------------


@app.route("/update/<int:candidate_id>", methods=["PUT"])
def update_candidate(candidate_id):
    data = request.json

    new_status = data.get("status")
    new_interview = data.get("interview")

    conn = sqlite3.connect(DB)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT email, name FROM candidates WHERE id = ?",
        (candidate_id,),
    )

    candidate = cursor.fetchone()

    if not candidate:
        conn.close()
        return jsonify({"error": "Candidate not found"}), 404

    email, name = candidate

    cursor.execute(
        """
        UPDATE candidates
        SET status = ?, interview = ?
        WHERE id = ?
        """,
        (new_status, new_interview, candidate_id),
    )

    conn.commit()
    conn.close()

    update_text = (
        f"Hi {name}, your application status is now "
        f"{new_status}. Interview: {new_interview}"
    )

    send_email(
        email,
        "Motor Hub Application Update",
        update_text,
    )

    return jsonify({"message": "Candidate updated successfully"})


# -----------------------
# DELETE CANDIDATE
# -----------------------


@app.route("/delete/<int:candidate_id>", methods=["DELETE"])
def delete_candidate(candidate_id):
    conn = sqlite3.connect(DB)
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM candidates WHERE id = ?",
        (candidate_id,),
    )

    conn.commit()
    conn.close()

    return jsonify({"message": "Candidate deleted"})


# -----------------------
# RUN SERVER
# -----------------------


if __name__ == "__main__":
    app.run(debug=True)
