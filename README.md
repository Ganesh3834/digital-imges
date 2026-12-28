# DOTVERSE

Turns a photo into an animated dot-particle portrait (1080 x 1920, MP4 / GIF / PNG). CPU only.

## Install (Windows 11)

1. Install **Python 3.12 (64-bit)** from python.org. Tick "Add python.exe to PATH".
2. Unzip this folder, open it, type `cmd` in the address bar and press Enter.
3. Run:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Next time, double-click `run.bat`.

## Use

1. **Import Image** (or drag a photo onto the preview).
2. **Generate Dotted Portrait**.
3. Pick a style and an animation; use **Play / Pause / Restart**.
4. **Export MP4 / Export GIF / Save PNG Frames**.

Command line, without the window:

```bat
python main.py --image photo.jpg --export output\reel.mp4 --style "Pink-Purple Neon"
```

## Tips for i5-6500T / 8 GB

- Preview quality **Low** or **Medium** gives the smoothest playback. It does not affect export quality.
- Export at 30 FPS. 60 FPS doubles render time; 4K takes about 4x as long as 1080p.
- A 20 s reel at 1080p30 is 600 frames. Expect several minutes.
- Close browsers before a 4K export.

## Notes

- Face detection uses OpenCV's built-in Haar cascades (no AI model download). If no face is found,
  the centre of the photo gets the fine detail.
- Plain white or black photo frames are trimmed automatically.
- Heart particles appear in "E. Heart Particles", and in the timeline with the "Red Romantic" style.
- GIF exports are 540 x 960 at 15 FPS to keep the file usable.
- Set a timeline section to 0 seconds to skip it.
