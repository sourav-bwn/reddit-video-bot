# Reddit Video Bot

Creates TikTok/YouTube style videos from Reddit posts with TTS narration.

## Features
- Input specific Reddit post URL or fetch random popular post from subreddit
- TTS reads top comments with multiple voice options
- Text appears on screen synchronized with audio
- Custom background video and background music support
- NSFW filter (enabled by default)
- 1080x1920 vertical video format

## Requirements
- Python 3.10+
- ffmpeg (for video encoding)
- Pillow, which is in `requirements.txt`. ImageMagick is not needed.

### Captions and fonts

Captions are drawn with Pillow in `captions.py`, not with moviepy's `TextClip`.
That means no ImageMagick install and no fontconfig or security-policy setup.
The font is picked at render time from the first one that loads:

1. `Arial Bold.ttf`, `arialbd.ttf`, `Arial-Bold` - macOS and Windows
2. `DejaVuSans-Bold.ttf` - most Linux distributions
3. `LiberationSans-Bold.ttf`

If none of them is present, Pillow's built-in default font is used and the video
still renders. Comment text is wrapped by measured width, so long comments stay
inside the 1080px frame instead of running off the edge.

## Installation

```bash
cd reddit-video-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python app.py
```

### Web server

A Flask web UI and JSON API are also included (`flask` and `flask-cors` are in
requirements.txt):

```bash
python server.py
# open http://localhost:5000
```

## Tests

Offline unit tests for the fetcher, TTS naming, video audio assembly, the
download route and the caption layer. No network, Reddit API keys or video
rendering needed:

```bash
python -m unittest discover -s tests
```

## GUI Options
- **Reddit URL**: Paste a specific Reddit post link
- **Use random**: Fetch popular post from chosen subreddit
- **Comments**: Number of top comments to include (1-10)
- **Voice**: Select TTS voice (default, us_male, us_female, uk_male, uk_female)
- **Speed**: Adjust TTS speech rate
- **Background video**: Optional custom video file
- **Background music**: Optional audio file

## Output
Video saved to `output/` directory as `reddit_video_[timestamp].mp4`
