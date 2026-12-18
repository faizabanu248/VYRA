import os
import uuid
import threading

from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS

from downloader import get_media_info, download_media


app = Flask(
    __name__,
    template_folder="../frontend/templates",
    static_folder="../frontend/static"
)

CORS(app)

jobs = {}
jobs_lock = threading.Lock()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/info", methods=["POST"])
def media_info():
    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()

    try:
        info = get_media_info(url)
        return jsonify({"success": True, "media": info})

    except Exception as error:
        return jsonify({"error": str(error)}), 400


def run_download(job_id, url, format_id):

    def update_progress(progress):
        with jobs_lock:
            jobs[job_id].update(progress)

    try:
        filepath = download_media(
            url,
            format_id,
            update_progress
        )

        with jobs_lock:
            jobs[job_id].update({
                "status": "completed",
                "progress": 100,
                "filepath": filepath,
                "filename": os.path.basename(filepath)
            })

    except Exception as error:
        with jobs_lock:
            jobs[job_id].update({
                "status": "error",
                "error": str(error)
            })


@app.route("/api/download", methods=["POST"])
def start_download():

    data = request.get_json(silent=True) or {}

    url = data.get("url", "").strip()
    format_id = str(data.get("format_id", "")).strip()

    if not url or not format_id:
        return jsonify({
            "error": "URL and quality are required."
        }), 400

    try:
        get_media_info(url)

    except Exception as error:
        return jsonify({"error": str(error)}), 400

    job_id = str(uuid.uuid4())

    with jobs_lock:
        jobs[job_id] = {
            "status": "starting",
            "progress": 0
        }

    thread = threading.Thread(
        target=run_download,
        args=(job_id, url, format_id),
        daemon=True
    )

    thread.start()

    return jsonify({
        "success": True,
        "job_id": job_id
    }), 202


@app.route("/api/status/<job_id>")
def download_status(job_id):

    with jobs_lock:
        job = jobs.get(job_id)

        if not job:
            return jsonify({"error": "Download not found."}), 404

        result = {
            key: value
            for key, value in job.items()
            if key != "filepath"
        }

    if result["status"] == "completed":
        result["download_url"] = f"/api/file/{job_id}"

    return jsonify(result)


@app.route("/api/file/<job_id>")
def download_file(job_id):

    with jobs_lock:
        job = jobs.get(job_id)

        if not job or job.get("status") != "completed":
            return jsonify({"error": "File not ready."}), 404

        filepath = job["filepath"]
        filename = job["filename"]

    if not os.path.isfile(filepath):
        return jsonify({"error": "File not found."}), 404

    return send_file(
        filepath,
        as_attachment=True,
        download_name=filename
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)