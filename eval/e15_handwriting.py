"""Offline synthetic test only. Supply local fonts, e.g. Ink Free and Segoe Script."""
import argparse
import json
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common.classroom import CENTRES, questions, trace
from decode.handwriting import transcribe


def simulate(centre, font_path, seed):
    rng = random.Random(seed)
    page = Image.new("RGB", (1680, 1500), "white")
    draw = ImageDraw.Draw(page)
    for i, q in enumerate(questions(centre)):
        x = 65
        for word in f"{i+1}. {q}".split():
            font = ImageFont.truetype(str(font_path), rng.randint(37, 41))
            draw.text((x, 86 + i * 138 + rng.randint(-3, 3)), word, font=font, fill="#192a52")
            x += draw.textlength(word, font=font) + rng.randint(13, 19)
    img = cv2.cvtColor(np.array(page), cv2.COLOR_RGB2BGR)
    matrix = cv2.getRotationMatrix2D((840, 750), rng.uniform(-3, 3), 1)
    img = cv2.warpAffine(img, matrix, (1680, 1500), borderMode=cv2.BORDER_REPLICATE)
    return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 78])[1], 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fonts", nargs="+", type=Path)
    parser.add_argument("--count", type=int, default=10)
    args = parser.parse_args()
    dest = Path("outputs/e15")
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "trials.jsonl").open("w", encoding="utf8") as stream:
        for font in args.fonts:
            for i, centre in enumerate(CENTRES[:args.count]):
                lines = transcribe(simulate(centre, font, i))
                result = trace(" ".join(line["text"] for line in lines))
                row = dict(font=font.name, expected=centre, **result)
                print(json.dumps(row), file=stream, flush=True)
                print(row, flush=True)
                if i == 0:
                    print([line["text"] for line in lines], flush=True)
