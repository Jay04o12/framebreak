#!/usr/bin/env python3
"""FrameBreak - frame-by-frame video breakdown for editors.

Extract frames at any FPS, build contact sheets, detect big visual
changes (cuts / transitions) and summarise audio loudness per second.
Requires ffmpeg + ffprobe on PATH. Pillow is optional (contact sheets
and change detection); without it, frame extraction still works.
"""
import argparse, csv, json, math, shutil, subprocess, sys
from pathlib import Path

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Command failed: {' '.join(cmd)}\n{r.stderr.strip()}")
    return r.stdout

def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "format=duration,size", "-show_entries",
               "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate,channels",
               "-of", "json", str(path)])
    return json.loads(out)

def fps_of(stream):
    num, _, den = stream.get("r_frame_rate", "0/1").partition("/")
    den = float(den or 1)
    return float(num) / den if den else 0.0

def extract_frames(video, outdir, fps, width):
    outdir.mkdir(parents=True, exist_ok=True)
    vf = f"fps={fps},scale={width}:-2" if fps else f"scale={width}:-2"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf", vf,
         "-q:v", "3", str(outdir / "frame-%05d.jpg")])
    return sorted(outdir.glob("frame-*.jpg"))

def contact_sheets(frames, outdir, cols=6, rows=5, label_fps=None):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("Pillow not installed - skipping contact sheets (pip install Pillow)")
        return []
    sheets = []
    per = cols * rows
    for s in range(math.ceil(len(frames) / per)):
        part = frames[s * per:(s + 1) * per]
        thumb = Image.open(part[0]); tw, th = thumb.size
        sheet = Image.new("RGB", (cols * (tw + 6), rows * (th + 24)), "white")
        d = ImageDraw.Draw(sheet)
        for k, f in enumerate(part):
            x, y = (k % cols) * (tw + 6) + 3, (k // cols) * (th + 24) + 3
            sheet.paste(Image.open(f).resize((tw, th)), (x, y))
            idx = s * per + k + 1
            label = f"f{idx}" + (f"  {(idx - 1) / label_fps:.2f}s" if label_fps else "")
            d.text((x + 4, y + th + 5), label, fill="black")
        p = outdir / f"contact-sheet-{s + 1}.jpg"
        sheet.save(p, quality=88); sheets.append(p)
    return sheets

def change_report(frames, outdir, fps, threshold):
    """Mean absolute pixel difference between consecutive frames -> CSV + cuts."""
    try:
        from PIL import Image
        import numpy as np
    except ImportError:
        print("Pillow/numpy not installed - skipping change report")
        return [], None
    prev, rows, cuts = None, [], []
    for i, f in enumerate(frames):
        arr = np.asarray(Image.open(f).convert("RGB"), dtype=np.float32)
        score = 0.0 if prev is None else float(np.mean(np.abs(arr - prev)))
        rows.append([i + 1, round(i / fps, 4) if fps else "", round(score, 3),
                     round(float(arr.mean()), 2)])
        if score >= threshold:
            cuts.append((i + 1, round(i / fps, 3) if fps else None, round(score, 2)))
        prev = arr
    csv_path = outdir / "frame-changes.csv"
    with open(csv_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["frame", "time_s", "change_score", "mean_brightness"])
        w.writerows(rows)
    return cuts, csv_path

def audio_report(video, outdir):
    """Per-second RMS loudness (dBFS) using ffmpeg astats, if audio exists."""
    r = subprocess.run(["ffmpeg", "-i", str(video), "-vn", "-af",
                        "astats=metadata=1:reset=48000,"
                        "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-",
                        "-f", "null", "-"], capture_output=True, text=True)
    levels = [ln.split("=")[-1] for ln in r.stdout.splitlines() if "RMS_level" in ln]
    if not levels:
        return None
    p = outdir / "audio-loudness.csv"
    with open(p, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["second", "rms_dbfs"])
        for i, v in enumerate(levels):
            w.writerow([i, v])
    return p

def main(argv=None):
    ap = argparse.ArgumentParser(description="Frame-by-frame video breakdown for editors")
    ap.add_argument("video", help="input video file")
    ap.add_argument("-o", "--out", default="framebreak-out", help="output folder")
    ap.add_argument("--fps", type=float, default=0,
                    help="frames per second to extract (0 = source FPS, frame-by-frame)")
    ap.add_argument("--width", type=int, default=426, help="extracted frame width")
    ap.add_argument("--threshold", type=float, default=18.0,
                    help="change score that counts as a cut/transition")
    a = ap.parse_args(argv)
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found on PATH - install ffmpeg first")
    video = Path(a.video)
    if not video.exists():
        sys.exit(f"File not found: {video}")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    info = probe(video)
    vstream = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
    source_fps = fps_of(vstream)
    fps = a.fps or source_fps
    print(f"{video.name}: {vstream.get('width')}x{vstream.get('height')}, "
          f"source {source_fps:g} fps, duration {float(info['format']['duration']):.2f}s")
    print(f"Extracting at {fps:g} fps ...")
    frames = extract_frames(video, out / "frames", a.fps, a.width)
    print(f"  {len(frames)} frames -> {out / 'frames'}")
    sheets = contact_sheets(frames, out, label_fps=fps)
    print(f"  {len(sheets)} contact sheet(s)")
    cuts, csv_path = change_report(frames, out, fps, a.threshold)
    if csv_path:
        print(f"  change report -> {csv_path}")
        print(f"  {len(cuts)} likely cut(s)/transition(s):")
        for frame, t, score in cuts:
            print(f"    frame {frame}  t={t}s  score={score}")
    audio = audio_report(video, out)
    print(f"  audio loudness -> {audio}" if audio else "  no audio track found")
    (out / "probe.json").write_text(json.dumps(info, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
