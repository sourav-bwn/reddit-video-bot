import hashlib
from gtts import gTTS
from typing import List
from pathlib import Path


class TTSGenerator:
    VOICES = {
        "default": "com",
        "us_male": "com",
        "us_female": "com",
        "uk_male": "co.uk",
        "uk_female": "co.uk",
    }

    def __init__(self, output_dir: str = "temp_audio"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def _voice_settings(self, voice: str, speed: float) -> tuple:
        """Resolve the gTTS accent and the slow flag for a voice and speed."""
        return self.VOICES.get(voice, "com"), speed < 0.8

    def _output_file(self, text: str, voice: str, speed: float) -> Path:
        """Cache path for one line.

        The digest covers the accent and the slow flag as well as the text:
        keying on the text alone made a second run with a different voice reuse
        (and overwrite) the same file, so the chosen voice was silently ignored.
        """
        tld, slow = self._voice_settings(voice, speed)
        digest = hashlib.md5(
            "\0".join((tld, "slow" if slow else "normal", text)).encode("utf-8")
        ).hexdigest()[:12]
        return self.output_dir / f"audio_{digest}.mp3"

    def generate_audio(
        self, text: str, voice: str = "default", speed: float = 1.0
    ) -> str:
        tld, slow = self._voice_settings(voice, speed)
        output_file = self._output_file(text, voice, speed)

        gTTS(text=text, lang="en", tld=tld, slow=slow).save(str(output_file))

        return str(output_file)

    def generate_batch(
        self, texts: List[str], voice: str = "default", speed: float = 1.0
    ) -> List[str]:
        audio_files = []
        for text in texts:
            if not text.strip():
                continue
            tld, slow = self._voice_settings(voice, speed)
            output_file = self._output_file(text, voice, speed)

            gTTS(text=text, lang="en", tld=tld, slow=slow).save(str(output_file))
            audio_files.append(str(output_file))

        return audio_files

    def cleanup(self):
        for f in self.output_dir.glob("*.mp3"):
            f.unlink()
