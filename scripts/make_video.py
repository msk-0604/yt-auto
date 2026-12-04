"""台本ファイル(JSON) → 音声・字幕つき動画(mp4)＋サムネイル＋概要欄テキスト。

使い方: python scripts/make_video.py scripts_data/001_sim.json
出力:   output/<台本ファイル名>/video.mp4, thumbnail.png, description.txt
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np
import pyopenjtalk
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
W, H = 1920, 1080
SR = 48000
SPEED = 1.0   # 60代以上向けなので、ゆっくりめ
PAUSE = 0.45

BG = (247, 249, 246)
ACCENT = (34, 120, 90)
INK = (30, 34, 32)
SUB = (90, 100, 96)

# 読み上げで誤読しやすい語の置き換え(字幕はそのまま)
READ_FIX = {"SIM": "シム", "MNP": "エムエヌピー", "LINE": "ライン", "PR": "ピーアール"}


def font(size):
    return ImageFont.truetype(FONT, size)


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=fnt) > max_w:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def render(title, bullets, caption, idx, total, path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 24, H], fill=ACCENT)
    if bullets:
        d.text((120, 90), title, font=font(84), fill=ACCENT)
        y = 270
        for b in bullets:
            d.ellipse([130, y + 26, 152, y + 48], fill=ACCENT)
            d.text((190, y), b, font=font(66), fill=INK)
            y += 125
    else:
        d.multiline_text((W // 2, 380), title, font=font(116), fill=INK,
                         anchor="mm", align="center", spacing=30)
    band_top = H - 250
    d.rectangle([0, band_top, W, H], fill=(24, 30, 28))
    f = font(60)  # 字幕は大きめ
    lines = wrap(d, caption, f, W - 200)
    ty = band_top + (250 - len(lines) * 78) // 2
    for ln in lines:
        d.text((W // 2, ty), ln, font=f, fill=(255, 255, 255), anchor="ma")
        ty += 78
    d.rectangle([0, band_top - 8, int(W * idx / total), band_top], fill=ACCENT)
    img.save(path)


def reading(text):
    for k, v in READ_FIX.items():
        text = text.replace(k, v)
    return text


def tts(text, path):
    x, sr = pyopenjtalk.tts(text, speed=SPEED)
    assert sr == SR
    x = np.concatenate([x, np.zeros(int(SR * PAUSE))])
    x = np.clip(x, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(x.tobytes())
    return len(x) / SR


def thumbnail(t, path):
    th = Image.new("RGB", (1280, 720), BG)
    d = ImageDraw.Draw(th)
    d.rectangle([0, 0, 1280, 140], fill=ACCENT)
    d.text((640, 70), t["top"], font=font(62), fill="white", anchor="mm")
    d.text((640, 320), t["main"], font=font(104), fill=INK, anchor="mm")
    d.text((640, 480), t["accent"], font=font(124), fill=ACCENT, anchor="mm")
    d.text((640, 640), t["sub"], font=font(54), fill=SUB, anchor="mm")
    th.save(path)


def fmt_ts(sec):
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def main(script_path):
    spec = json.load(open(script_path, encoding="utf-8"))
    name = os.path.splitext(os.path.basename(script_path))[0]
    out = os.path.join(ROOT, "output", name)
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)

    todo = [l for s in spec["scenes"] for l in s["lines"] if "［" in (l if isinstance(l, str) else l[0])]
    if todo and "--draft" not in sys.argv:
        print("未記入の［ ］が残っています。実際の数字を入れてから作ってください（試作は --draft）:")
        for t in todo:
            print("  -", t if isinstance(t, str) else t[0])
        sys.exit(1)

    flat = []
    for s in spec["scenes"]:
        for l in s["lines"]:
            cap, read = (l, None) if isinstance(l, str) else (l[0], l[1])
            flat.append((s, cap, read or reading(cap)))

    concat, chapters, t = [], [], 0.0
    last_scene = None
    for i, (scene, cap, read) in enumerate(flat):
        if scene is not last_scene:
            chapters.append((t, scene.get("chapter", scene["title"].replace("\n", ""))))
            last_scene = scene
        wav = os.path.join(work, f"{i:03d}.wav")
        t += tts(read, wav)
        png = os.path.join(work, f"{i:03d}.png")
        render(scene["title"], scene.get("bullets", []), cap, i + 1, len(flat), png)
        seg = os.path.join(work, f"{i:03d}.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", png, "-i", wav,
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", seg,
        ], check=True)
        concat.append(f"file '{seg}'")
    lst = os.path.join(work, "list.txt")
    open(lst, "w").write("\n".join(concat))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c", "copy", os.path.join(out, "video.mp4")], check=True)
    thumbnail(spec["thumbnail"], os.path.join(out, "thumbnail.png"))

    desc = [spec["description"], "", "▼ 目次"]
    desc += [f"{fmt_ts(ts)} {c}" for ts, c in chapters]
    desc += ["", "▼ 動画で紹介したサービス", "※ このリンクにはPR（アフィリエイトリンク）を含みます"]
    desc += [f"・{l['name']}：{l['url']}" for l in spec.get("links", [])]
    if spec.get("sources"):
        desc += ["", "▼ 参考にした情報"] + [f"・{u}" for u in spec["sources"]]
    desc += ["", "音声：Open JTalk"]
    if any("［" in l["name"] + l["url"] for l in spec.get("links", [])):
        print("注意: 概要欄のアフィリエイトリンクが未記入です（投稿前に差し替え）")
    open(os.path.join(out, "description.txt"), "w", encoding="utf-8").write("\n".join(desc))
    print(f"完成: {out}  長さ {fmt_ts(t)}")


if __name__ == "__main__":
    main(sys.argv[1])
