import io, re, tempfile, subprocess, urllib.request
from pathlib import Path
from flask import Flask, request, jsonify, send_file
import yt_dlp, imageio_ffmpeg

app = Flask(__name__)
HERE = Path(__file__).parent
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
LINK = re.compile(r"^https://(www\.)?instagram\.com/([\w.]+/)?(reel|reels|p)/([\w-]+)")

def options(**extra):
    o = {"quiet": True, "noplaylist": True, "ffmpeg_location": FFMPEG, **extra}
    if (HERE / "cookies.txt").exists():
        o["cookiefile"] = str(HERE / "cookies.txt")
    return o

def link():
    m = LINK.match(request.args.get("url", "").strip())
    if not m:
        raise ValueError("Paste a full Instagram reel link.")
    return m.group(0), m.group(4)

@app.errorhandler(Exception)
def failed(e):
    msg = str(e) if isinstance(e, ValueError) else \
        "Could not get this reel. Check that it is public, then try again."
    app.logger.error(e)
    return jsonify(error=msg), 400

@app.get("/")
def home():
    return send_file(HERE / "index.html")

@app.get("/info")
def info():
    url, _ = link()
    with yt_dlp.YoutubeDL(options()) as y:
        d = y.extract_info(url, download=False)
    return jsonify(title=d.get("title") or "Reel", caption=d.get("description") or "")

@app.get("/file/<kind>")
def file(kind):
    url, code = link()
    if kind in ("thumbnail", "caption"):
        with yt_dlp.YoutubeDL(options()) as y:
            d = y.extract_info(url, download=False)
        if kind == "caption":
            data = (d.get("description") or "").encode("utf-8")
            name = f"{code}.txt"
        else:
            data = urllib.request.urlopen(d["thumbnail"], timeout=30).read()
            name = f"{code}.jpg"
    elif kind in ("reel", "audio"):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "video.mp4"
            with yt_dlp.YoutubeDL(options(outtmpl=str(src), merge_output_format="mp4",
                                          format="bv*+ba/b")) as y:
                y.download([url])
            out, name = src, f"{code}.mp4"
            if kind == "audio":
                out, name = Path(tmp) / "audio.mp3", f"{code}.mp3"
                r = subprocess.run([FFMPEG, "-i", str(src), "-vn", "-q:a", "2", str(out)],
                                   capture_output=True)
                if r.returncode:
                    raise ValueError("This reel has no audio to save.")
            data = out.read_bytes()
    else:
        raise ValueError("Unknown download type.")
    return send_file(io.BytesIO(data), as_attachment=True, download_name=name)

if __name__ == "__main__":
    app.run(port=5000)
