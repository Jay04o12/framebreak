import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import framebreak

def make_sample(path):
    subprocess.run(["ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=red:s=320x240:r=10:d=1",
                    "-f", "lavfi", "-i", "color=blue:s=320x240:r=10:d=1",
                    "-f", "lavfi", "-i", "sine=frequency=440:d=2",
                    "-filter_complex", "[0][1]concat=n=2:v=1:a=0[v]",
                    "-map", "[v]", "-map", "2:a", "-shortest", str(path)], check=True)

def test_end_to_end(tmp_path):
    video = tmp_path / "sample.mp4"; make_sample(video)
    out = tmp_path / "out"
    assert framebreak.main([str(video), "-o", str(out), "--fps", "10"]) == 0
    frames = sorted((out / "frames").glob("*.jpg"))
    assert len(frames) == 20
    assert (out / "frame-changes.csv").exists()
    assert (out / "probe.json").exists()
    rows = (out / "frame-changes.csv").read_text().strip().splitlines()
    assert len(rows) == 21  # header + 20 frames
    # the red->blue cut at 1.0s must be the biggest change
    scores = [float(r.split(",")[2]) for r in rows[1:]]
    assert scores.index(max(scores)) == 10
