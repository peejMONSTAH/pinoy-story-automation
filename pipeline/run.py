"""Daily Pinoy moral-lesson Short generator.

Steps: story (Gemini) -> images (Pollinations or Gemini) -> Tagalog TTS (edge-tts)
-> Ken Burns clips + burned subtitles + music (ffmpeg) -> out/<date>/final.mp4 + meta.json
"""
import asyncio
import datetime as dt
import json
import math
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from google import genai
import edge_tts

ROOT = Path(__file__).resolve().parent.parent
TEXT_MODEL = os.getenv("TEXT_MODEL") or "gemini-3.1-flash-lite"
IMAGE_MODEL = os.getenv("IMAGE_MODEL")
POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY")
VOICE = os.getenv("TTS_VOICE") or random.choice(["fil-PH-BlessicaNeural", "fil-PH-AngeloNeural"])
W, H, FPS = 1080, 1920, 30
OUT = ROOT / (os.getenv("SHORTS_OUTPUT_DIR") or f"out/{dt.date.today().isoformat()}")

STYLE = ("Warm 2D Filipino animation storyboard style, soft painterly lighting, expressive faces, "
         "cinematic emotional mood, vertical 9:16 composition, no text or letters in the image.")

STORY_PROMPT = """Ikaw ay isang manunulat para sa isang Pinoy animation YouTube channel na gumagawa ng
emosyonal na kuwentong may aral (estilo ng "Hindi Ko Nireplyan ang Huling Text ng Lolo Ko",
"Pinalayas Ako sa Sarili Kong Bahay"). Sumulat ng BAGONG orihinal na kuwento para sa 60-90 segundong
vertical Short. Iwasan ang mga paksang ito na nagamit na: {used}.

Istruktura (7-9 na eksena): HOOK (unang linya, nakakagulat, first-person) -> buhay bago ang problema
-> CONFLICT -> paglala -> TWIST -> pagsisisi/pagbabago -> huling eksena na nagsisimula sa "ARAL:".
Bawat eksena: 1-3 maiikling pangungusap ng natural na Tagalog narration (kabuuang ~170-220 salita).
Ang "visual" ay English image prompt na naglalarawan ng eksena; ulitin ang parehong itsura ng mga
karakter sa bawat eksena (gamitin ang "characters" description)."""

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Tagalog YouTube title, emotional, <70 chars"},
        "description": {"type": "string", "description": "Tagalog description 2-3 sentences + aral"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "characters": {"type": "string", "description": "English consistent look of each character"},
        "scenes": {"type": "array", "items": {"type": "object", "properties": {
            "narration": {"type": "string"},
            "visual": {"type": "string"},
            "mood": {"type": "string", "enum": ["calm", "sad", "tense", "rain", "hopeful"]}},
            "required": ["narration", "visual", "mood"]}, "minItems": 7, "maxItems": 9},
    },
    "required": ["title", "description", "hashtags", "characters", "scenes"],
}


def ffmpeg(*args):
    try:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *args],
                       cwd=OUT, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"FFmpeg could not create {args[-1]}: {error.stderr.strip()}") from error


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def write_story(client, used):
    response = client.models.generate_content(
        model=TEXT_MODEL,
        contents=STORY_PROMPT.format(used=", ".join(used[-60:]) or "wala"),
        config={"response_mime_type": "application/json", "response_json_schema": SCHEMA},
    )
    if not response.text:
        raise RuntimeError("Gemini returned no story text")
    story = json.loads(response.text)
    if not 7 <= len(story["scenes"]) <= 9 or any(not scene["narration"].strip() for scene in story["scenes"]):
        raise ValueError("Gemini must return 7–9 scenes with narration")
    return story


def pollinations_requests():
    interval = 5 if POLLINATIONS_API_KEY else 46
    next_request = 0.0
    while True:
        time.sleep(max(0.0, next_request - time.monotonic()))
        next_request = time.monotonic() + interval
        yield


def make_image(client, prompt, path, pollinations_slots):
    if IMAGE_MODEL:
        response = client.models.generate_content(
            model=IMAGE_MODEL,
            contents=prompt,
            config={"response_modalities": ["IMAGE"], "image_config": {"aspect_ratio": "9:16"}},
        )
        for part in response.parts or []:
            if part.inline_data and part.inline_data.data and not part.thought:
                path.write_bytes(part.inline_data.data)
                return
        raise RuntimeError("Gemini returned no scene image")

    headers = {"User-Agent": "Mozilla/5.0"}
    endpoint = "https://image.pollinations.ai/prompt"
    width, height = 432, 768
    if POLLINATIONS_API_KEY:
        endpoint = "https://gen.pollinations.ai/image"
        headers["Authorization"] = f"Bearer {POLLINATIONS_API_KEY}"
        width, height = 576, 1024
    prompt_path = urllib.parse.quote(prompt[:900], safe="")
    seed = random.randint(1, 10**6)
    req = urllib.request.Request(f"{endpoint}/{prompt_path}?width={width}&height={height}&seed={seed}",
                                 headers=headers)
    for attempt in range(3):
        next(pollinations_slots)
        try:
            with urllib.request.urlopen(req, timeout=90) as response:
                if not response.headers.get_content_type().startswith("image/"):
                    raise RuntimeError("Pollinations returned a non-image response")
                path.write_bytes(response.read())
                return
        except (urllib.error.URLError, TimeoutError) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code != 429 and error.code < 500:
                raise RuntimeError(f"Pollinations returned HTTP {error.code}") from error
            if attempt == 2:
                raise RuntimeError("Pollinations image request failed after three attempts") from error
            print("  Pollinations image request failed; retrying after the rate-limit interval", file=sys.stderr)


async def tts(text, path):
    await edge_tts.Communicate(text, VOICE, rate="-5%").save(str(path))


def srt_time(t):
    ms = int(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def build_clip(i, img, voice, narration, mood):
    voice_seconds = duration(voice)
    frames = math.ceil((voice_seconds + 0.4) * FPS)
    clip_seconds = frames / FPS
    zoom_in = i % 2 == 0
    z = "min(zoom+0.0007,1.18)" if zoom_in else "if(eq(on,0),1.18,max(zoom-0.0007,1.0))"
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}")
    if mood in ("sad", "rain"):
        vf += ",eq=saturation=0.75:brightness=-0.04"
    if mood == "tense":
        vf += ",crop=iw-16:ih-16:8+4*sin(t*25):8+4*cos(t*21),scale=%d:%d" % (W, H)
    if mood == "rain":
        vf += ",noise=alls=18:allf=t"
    vf += ",vignette=PI/5"
    # subtitles: split narration into ~5-word chunks spread over the clip
    words = narration.split()
    chunks = [" ".join(words[k:k + 5]) for k in range(0, len(words), 5)] or [""]
    step = voice_seconds / len(chunks)
    srt = OUT / f"s{i}.srt"
    srt.write_text("\n".join(f"{n+1}\n{srt_time(n*step)} --> {srt_time((n+1)*step)}\n{c}\n"
                             for n, c in enumerate(chunks)), "utf-8")
    style = ("FontName=Arial,FontSize=15,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             "BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=70")
    vf += f",subtitles=s{i}.srt:force_style='{style}'"
    out = OUT / f"c{i}.mp4"
    ffmpeg("-y", "-i", img.name, "-i", voice.name, "-vf", vf, "-t", f"{clip_seconds:.6f}",
           "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-ar", "44100", "-ac", "2", "-af", "apad", out.name)
    return out, clip_seconds


def assemble(clips):
    # Advance by the video frame count, since AAC padding changes the MP4 container duration.
    (OUT / "list.txt").write_text("".join(f"file '{clip.name}'\nduration {seconds:.6f}\n"
                                         for clip, seconds in clips))
    ffmpeg("-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "story.mp4")
    music = sorted((ROOT / "assets" / "music").glob("*.mp3"))
    final = OUT / "final.mp4"
    if not music:
        (OUT / "story.mp4").replace(final)
        return final
    track = random.choice(music)
    ffmpeg("-y", "-i", "story.mp4", "-stream_loop", "-1", "-i", str(track), "-filter_complex",
           "[1:a]volume=0.12,afade=t=in:d=2[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", "final.mp4")
    return final


def main():
    client = genai.Client()
    hist = ROOT / "history.json"
    used = json.loads(hist.read_text("utf-8")) if hist.exists() else []
    OUT.mkdir(parents=True, exist_ok=True)
    print("1/4 Writing story...")
    story = write_story(client, used)
    (OUT / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), "utf-8")
    print("   ", story["title"])
    clips = []
    pollinations_slots = pollinations_requests()
    for i, sc in enumerate(story["scenes"]):
        print(f"2-3/4 Scene {i+1}/{len(story['scenes'])}: image + voice")
        img, voice = OUT / f"i{i}.png", OUT / f"v{i}.mp3"
        make_image(client, f"{STYLE} Characters: {story['characters']}. Scene: {sc['visual']}",
                   img, pollinations_slots)
        asyncio.run(tts(sc["narration"], voice))
        clips.append(build_clip(i, img, voice, sc["narration"], sc["mood"]))
    print("4/4 Assembling...")
    final = assemble(clips)
    tags = " ".join(h if h.startswith("#") else "#" + h for h in story["hashtags"])
    meta = {"title": story["title"][:95], "description": f"{story['description']}\n\n{tags} #Shorts",
            "tags": [h.lstrip("#") for h in story["hashtags"]], "video": str(final)}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    seconds = duration(final)
    if not 60 <= seconds <= 90:
        print(f"  Video duration {seconds:.1f}s is outside the 60–90s target", file=sys.stderr)
    used.append(story["title"])
    hist.write_text(json.dumps(used, ensure_ascii=False, indent=1), "utf-8")
    print(f"Done: {final} ({seconds:.0f}s)")


if __name__ == "__main__":
    main()
