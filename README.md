# FrameBreak

**Frame-by-frame video breakdown for editors.** Point FrameBreak at any
video and get every frame, labelled contact sheets, a list of likely
cuts/transitions, and a per-second audio loudness report — useful for
studying reference edits, text animation timing and sound sync.

## Why

Editors learn by breaking down other people's edits: when does the text
land, how many frames does the transition take, where exactly does the
whoosh hit? FrameBreak turns a reference video into frames and numbers
you can scrub, measure and recreate.

## Install

Requires [ffmpeg](https://ffmpeg.org/) (`ffmpeg` + `ffprobe` on PATH).
Python 3.9+. Optional: Pillow + numpy for contact sheets and cut detection.

```bash
pip install Pillow numpy   # optional but recommended
```

## Usage

```bash
# Frame-by-frame at the source FPS (e.g. every frame of a 60fps video)
python3 framebreak.py reference.mp4

# Sample at 6 fps for a quick overview
python3 framebreak.py reference.mp4 --fps 6 -o breakdown/

# Bigger frames, stricter cut detection
python3 framebreak.py reference.mp4 --width 640 --threshold 25
```

## Output

```
framebreak-out/
├── frames/frame-00001.jpg ...   every extracted frame
├── contact-sheet-1.jpg ...      labelled grids (frame no. + timestamp)
├── frame-changes.csv            per-frame change score + brightness
├── audio-loudness.csv           per-second RMS loudness (dBFS)
└── probe.json                   ffprobe metadata
```

Likely cuts/transitions (frames whose change score passes
`--threshold`) are printed to the terminal with frame number and time.

## Example

```bash
python3 framebreak.py my-reel.mp4 --fps 30
# my-reel.mp4: 1080x1920, source 30 fps, duration 19.20s
# Extracting at 30 fps ...
#   576 frames -> framebreak-out/frames
#   20 contact sheet(s)
#   8 likely cut(s)/transition(s):
#     frame 99  t=3.267s  score=83.43
#     ...
```

## Roadmap

- [ ] Sound-effect onset markers aligned to frames
- [ ] Text-region tracking (when does on-screen text appear/disappear)
- [ ] HTML report with scrub-able frame strip
- [ ] Batch mode for a folder of references

## License

MIT — see [LICENSE](LICENSE).
