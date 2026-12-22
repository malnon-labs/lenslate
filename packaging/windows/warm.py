"""Build step: a real read in every reader mode, so that each model is fetched into the bundle (some load only on
their first use). Fails when a mode does not answer. usage: warm.py OCR_SERVER PROBE.png"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw

server, probe = sys.argv[1:3]
i = Image.new("RGB", (320, 64))
ImageDraw.Draw(i).text((10, 20), "Hello 123", fill=(255, 255, 255))
i.save(probe)
asks = [{"path": probe}, {"op": "detect", "path": probe}, {"op": "read_lines", "path": probe, "boxes": [[0, 0, 320, 64]]}]
for name, value in (("SCRIPT", "cjk"), ("SCRIPT", "korean"), ("SCRIPT", "eslav"), ("READER", "meiki")):
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", server], env=dict(os.environ, **{"LENSLATE_OCR_" + name: value}),
                       input="".join(json.dumps(a) + "\n" for a in asks), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    answers = [line for line in r.stdout.splitlines() if line.startswith("{")]
    if len(answers) < 3 or any('"error"' in a for a in answers):
        sys.exit("the reader failed with %s=%s\n%s\n%s" % (name, value, r.stdout[-1500:], r.stderr[-1500:]))
    print("ok", value)
