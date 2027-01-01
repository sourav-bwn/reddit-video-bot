from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import threading
import os
import uuid
from pathlib import Path
from reddit_fetcher import RedditFetcher
from tts_generator import TTSGenerator
from video_generator import VideoGenerator

app = Flask(__name__, template_folder="templates")
CORS(app)

jobs = {}

# Finished jobs are kept so /api/status can still answer after the fact, but not
# for ever: every request used to add an entry that was never removed.
MAX_RETAINED_JOBS = 50


def prune_jobs():
    """Drop the oldest finished jobs, never a running one."""
    finished = [job_id for job_id, job in jobs.items() if job.get("status") != "processing"]
    for job_id in finished[: max(0, len(finished) - MAX_RETAINED_JOBS)]:
        jobs.pop(job_id, None)

reddit_fetcher = RedditFetcher()
tts_generator = TTSGenerator()
video_generator = VideoGenerator(output_dir="output")
os.makedirs("output", exist_ok=True)


MAX_COMMENTS = 50
MIN_SPEED = 0.5
MAX_SPEED = 2.0


def validate_options(data):
    """Check a /api/generate payload and return the options it describes.

    Raises ValueError with a message meant for the client. A bad payload used to
    be accepted and start a job thread that failed a moment later with an opaque
    error, long after the client had been told the job was running.
    """
    use_random = bool(data.get("use_random", False))
    url = data.get("url", "")
    subreddit = data.get("subreddit", "AskReddit")

    if not use_random and not (isinstance(url, str) and url.strip()):
        raise ValueError("A post URL is required unless use_random is true")
    if use_random and not (isinstance(subreddit, str) and subreddit.strip()):
        raise ValueError("A subreddit is required when use_random is true")

    num_comments = data.get("num_comments", 5)
    if isinstance(num_comments, bool) or not isinstance(num_comments, int):
        raise ValueError("num_comments must be a whole number")
    if not 1 <= num_comments <= MAX_COMMENTS:
        raise ValueError(f"num_comments must be between 1 and {MAX_COMMENTS}")

    speed = data.get("speed", 1.0)
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        raise ValueError("speed must be a number")
    if not MIN_SPEED <= speed <= MAX_SPEED:
        raise ValueError(f"speed must be between {MIN_SPEED} and {MAX_SPEED}")

    voice = data.get("voice", "default")
    if voice not in TTSGenerator.VOICES:
        raise ValueError(f"Unknown voice: {voice}")

    return {
        "url": url,
        "subreddit": subreddit,
        "use_random": use_random,
        "num_comments": num_comments,
        "voice": voice,
        "speed": float(speed),
        "background_video": data.get("background_video"),
        "background_music": data.get("background_music"),
    }


@app.route("/api/generate", methods=["POST"])
def generate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    try:
        options = validate_options(data)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    url = options["url"]
    subreddit = options["subreddit"]
    use_random = options["use_random"]
    num_comments = options["num_comments"]
    voice = options["voice"]
    speed = options["speed"]
    background_video = options["background_video"]
    background_music = options["background_music"]

    job_id = str(uuid.uuid4())
    prune_jobs()
    jobs[job_id] = {"status": "processing", "progress": 0, "message": "Starting..."}

    def process_job():
        try:
            jobs[job_id]["message"] = "Fetching post..."
            jobs[job_id]["progress"] = 0.1

            if use_random:
                post = reddit_fetcher.get_popular_post(subreddit)
            else:
                post = reddit_fetcher.get_post_from_url(url)

            if not post:
                jobs[job_id] = {"status": "error", "message": "Could not fetch post"}
                return

            if post.is_nsfw:
                jobs[job_id] = {"status": "error", "message": "NSFW posts are filtered"}
                return

            jobs[job_id]["message"] = "Fetching comments..."
            jobs[job_id]["progress"] = 0.2

            comments = reddit_fetcher.get_comments(post.url, num_comments)

            if not comments:
                jobs[job_id] = {"status": "error", "message": "No comments found"}
                return

            texts_to_speak = []
            text_display = []
            authors = []

            for comment in comments:
                if len(comment.body) > 10:
                    texts_to_speak.append(comment.body)
                    text_display.append(comment.body[:200])
                    authors.append(comment.author)

            jobs[job_id]["message"] = "Generating TTS audio..."
            jobs[job_id]["progress"] = 0.4

            audio_files = tts_generator.generate_batch(texts_to_speak, voice, speed)

            jobs[job_id]["message"] = "Creating video..."
            jobs[job_id]["progress"] = 0.7

            output_filename = f"reddit_video_{job_id}.mp4"

            output_path = video_generator.create_video(
                audio_files,
                text_display,
                authors,
                output_filename,
                background_video,
                background_music,
            )

            tts_generator.cleanup()

            jobs[job_id] = {
                "status": "complete",
                "progress": 1.0,
                "message": "Done",
                "output": output_path,
            }

        except Exception as e:
            jobs[job_id] = {"status": "error", "message": str(e)}

    thread = threading.Thread(target=process_job)
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>", methods=["GET"])
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(job)


@app.route("/api/download/<filename>", methods=["GET"])
def download(filename):
    return send_from_directory("output", filename, as_attachment=True)


@app.route("/")
def index():
    return send_from_directory("templates", "index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
