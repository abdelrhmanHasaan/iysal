"""Tesseract adapter (tesseract-ocr 4.x with the `ara` LSTM model)."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

NAME = "tesseract"


def version():
    try:
        out = subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout
        return out.splitlines()[0].strip()
    except Exception:
        return "unavailable"


def available():
    return shutil.which("tesseract") is not None and _langs() >= {"ara"}


def _langs():
    import os
    env = dict(os.environ)
    prefix = env.get("TESSDATA_PREFIX")
    out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, env=env).stdout
    return {l.strip() for l in out.splitlines()[1:] if l.strip()}


class Engine:
    name = NAME
    psm = 6

    def __init__(self, langs="ara+eng", psm=6):
        self.langs = langs
        self.psm = psm

    def describe(self):
        return {"engine": self.name, "version": version(), "langs": self.langs,
                "psm": self.psm, "oem": "LSTM (default)"}

    def read(self, image_path):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            tmp = f.name
        try:
            from PIL import Image
            Image.open(image_path).save(tmp)
            cmd = ["tesseract", tmp, "stdout", "-l", self.langs,
                   "--psm", str(self.psm), "--dpi", "300"]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            raw = p.stdout
        finally:
            Path(tmp).unlink(missing_ok=True)
        lines = [re.sub(r"\s+", " ", l).strip() for l in raw.splitlines()]
        return {"lines": [l for l in lines if l], "raw": raw}
