"""Generate Tagalog stories with original layered cartoon animation and narration."""
import asyncio
import datetime as dt
import json
import argparse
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
try:
    from .animation import render_clip
except ImportError:
    from animation import render_clip

ROOT = Path(__file__).resolve().parent.parent
TEXT_MODEL = os.getenv("TEXT_MODEL") or "gemini-3.1-flash-lite"
IMAGE_MODEL = os.getenv("IMAGE_MODEL")
POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY")
VOICE = os.getenv("TTS_VOICE") or random.choice(["fil-PH-BlessicaNeural", "fil-PH-AngeloNeural"])
GENERATED_BACKGROUNDS = os.getenv('GENERATED_BACKGROUNDS', '').lower() == 'true'
OUT = ROOT / (os.getenv("SHORTS_OUTPUT_DIR") or f"out/{dt.date.today().isoformat()}")

STYLE = ("Original clean 2D cartoon environment, warm Filipino neighborhood, rich architectural details, "
         "muted teal and terracotta palette, vertical 9:16 composition. Empty stage with floor at lower third. "
         "Background only, no people, no characters, no lettering.")

STORY_PROMPT = """Ikaw ay isang manunulat para sa isang Pinoy animation YouTube channel na gumagawa ng
emosyonal na kuwentong may aral (estilo ng "Hindi Ko Nireplyan ang Huling Text ng Lolo Ko",
"Pinalayas Ako sa Sarili Kong Bahay"). Sumulat ng BAGONG orihinal na kuwento para sa 60-90 segundong
vertical Short. Iwasan ang mga paksang ito na nagamit na: {used}.

Istruktura (7-9 na eksena): HOOK (unang linya, nakakagulat, first-person) -> buhay bago ang problema
-> CONFLICT -> paglala -> TWIST -> pagsisisi/pagbabago -> huling eksena na nagsisimula sa "ARAL:".
Bawat eksena: 1-3 maiikling pangungusap ng natural na Tagalog narration (kabuuang ~170-220 salita).
Ang "visual" ay English background-only image prompt. Walang tao sa background.
Create 2-4 original cast members. Each needs a stable id, name, skin/shirt/hair hex colors,
age (child/adult/elder), hair_style (short/long), and glasses boolean.
Every scene has 1-2 actors referencing cast ids, a speaker id that is one of those actors,
setting (home/street/hospital/school/garden), shot (wide/close), and actor emotion
(neutral/happy/sad/angry/worried/surprised) and gesture
(talk/point/plead/wave/hands_up/walk). Match expressions and actions to the narration.
Keep the same cast ids and appearances throughout. Favor wide shots for two-person exchanges.
Each cast member chooses rig "worker" or "cartoon". Use the worker rig for at most one young adult
male with swept brown hair and a teal collared work shirt. Use cartoon for other characters.
For scenes on a street, use the detailed bundled neighborhood set. Use camera "push" for a
gentle camera move, or "static". Use caption_style "outline" for short bold outlined captions.
Tell an original story with a specific conflict, visible action and believable consequence."""

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Tagalog YouTube title, emotional, <70 chars"},
        "description": {"type": "string", "description": "Tagalog description 2-3 sentences + aral"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "characters": {"type": "string", "description": "English consistent look of each character"},
        "cast": {"type": "array", "minItems": 2, "maxItems": 4, "items": {
            "type": "object", "properties": {
                "id": {"type": "string"}, "name": {"type": "string"},
                "rig": {"type": "string", "enum": ["worker", "cartoon"]},
                "skin": {"type": "string"}, "shirt": {"type": "string"}, "hair": {"type": "string"},
                "age": {"type": "string", "enum": ["child", "adult", "elder"]},
                "hair_style": {"type": "string", "enum": ["short", "long"]},
                "glasses": {"type": "boolean"}},
            "required": ["id", "name", "rig", "skin", "shirt", "hair", "age", "hair_style", "glasses"]}},
        "scenes": {"type": "array", "items": {"type": "object", "properties": {
            "narration": {"type": "string"},
            "visual": {"type": "string"},
            "speaker": {"type": "string"},
            "setting": {"type": "string", "enum": ["home", "street", "hospital", "school", "garden"]},
            "shot": {"type": "string", "enum": ["wide", "close"]},
            "camera": {"type": "string", "enum": ["push", "static"]},
            "caption_style": {"type": "string", "enum": ["outline", "box"]},
            "actors": {"type": "array", "minItems": 1, "maxItems": 2, "items": {
                "type": "object", "properties": {
                    "character": {"type": "string"},
                    "emotion": {"type": "string", "enum": ["neutral", "happy", "sad", "angry", "worried", "surprised"]},
                    "gesture": {"type": "string", "enum": ["talk", "point", "plead", "wave", "hands_up", "walk"]}},
                "required": ["character", "emotion", "gesture"]}},
            "mood": {"type": "string", "enum": ["calm", "sad", "tense", "rain", "hopeful"]}},
            "required": ["narration", "visual", "mood", "speaker", "setting", "shot", "camera", "caption_style", "actors"]}, "minItems": 7, "maxItems": 9},
    },
    "required": ["title", "description", "hashtags", "characters", "cast", "scenes"],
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
    return prepare_story(story)


def prepare_story(story):
    """Validate cast references and accept stories saved by the previous pipeline."""
    from PIL import ImageColor
    if not story.get('scenes'):
        raise ValueError('A story needs at least one scene')
    story.setdefault('cast', [dict(id='narrator', name='Tagapagsalaysay', skin='#c88e64',
                                  shirt='#b96d57', hair='#302f3a', age='adult', hair_style='short')])
    cast = story['cast']
    if not cast or len({person['id'] for person in cast}) != len(cast):
        raise ValueError('Cast ids must be unique and the cast must contain at least one character')
    ids = {person['id'] for person in cast}
    if sum(person.get('rig') == 'worker' for person in cast) > 1:
        raise ValueError('The worker artwork represents one character per story')
    for person in cast:
        for color in ('skin', 'shirt', 'hair'):
            ImageColor.getrgb(person.get(color, '#c88e64'))
    for scene in story['scenes']:
        scene.setdefault('actors', [dict(character=cast[0]['id'], emotion='worried', gesture='talk')])
        if not 1 <= len(scene['actors']) <= 2:
            raise ValueError('Scenes must contain one or two actors')
        present = [action['character'] for action in scene['actors']]
        scene.setdefault('speaker', present[0])
        if not set(present).issubset(ids) or scene['speaker'] not in present or len(set(present)) != len(present):
            raise ValueError('Scene actors and speaker must reference distinct, present cast members')
        if not scene['narration'].strip():
            raise ValueError('Every scene needs narration')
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
    boundaries = []
    with path.open('wb') as audio:
        async for chunk in edge_tts.Communicate(text, VOICE, rate="-5%", boundary='WordBoundary').stream():
            if chunk['type'] == 'audio':
                audio.write(chunk['data'])
            elif chunk['type'] in ('WordBoundary', 'SentenceBoundary'):
                boundaries.append({key: chunk[key] for key in ('offset', 'duration', 'text')})
    path.with_suffix('.json').write_text(json.dumps(boundaries, ensure_ascii=False), 'utf-8')
    return boundaries



def assemble(clips):
    # Advance by the video frame count, since AAC padding changes the MP4 container duration.
    (OUT / "list.txt").write_text("".join(f"file '{clip.name}'\nduration {seconds:.6f}\n"
                                         for clip, seconds in clips))
    ffmpeg("-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy",
           "-movflags", "+faststart", "story.mp4")
    music = sorted((ROOT / "assets" / "music").glob("*.mp3"))
    final = OUT / "final.mp4"
    if not music:
        (OUT / "story.mp4").replace(final)
        return final
    track = random.choice(music)
    ffmpeg("-y", "-i", "story.mp4", "-stream_loop", "-1", "-i", str(track), "-filter_complex",
           "[1:a]volume=0.12,afade=t=in:d=2[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest",
           "-movflags", "+faststart", "final.mp4")
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--story', type=Path, help='Render an existing story JSON without calling the story API')
    args = parser.parse_args()
    client = genai.Client() if not args.story or GENERATED_BACKGROUNDS else None
    hist = ROOT / "history.json"
    used = json.loads(hist.read_text("utf-8")) if hist.exists() else []
    OUT.mkdir(parents=True, exist_ok=True)
    print("1/4 Writing story...")
    story = prepare_story(json.loads(args.story.read_text('utf-8'))) if args.story else write_story(client, used)
    (OUT / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), "utf-8")
    print("   ", story["title"])
    clips = []
    pollinations_slots = pollinations_requests()
    for i, sc in enumerate(story["scenes"]):
        print(f"2-3/4 Scene {i+1}/{len(story['scenes'])}: animated actors + voice", flush=True)
        voice = OUT / f"v{i}.mp3"
        scenery = None
        if GENERATED_BACKGROUNDS:
            scenery = OUT / f"i{i}.png"
            try:
                make_image(client, f"{STYLE} Setting: {sc['visual']}", scenery, pollinations_slots)
            except Exception as error:
                print(f"  Background unavailable ({type(error).__name__}); using built-in set", file=sys.stderr)
                scenery = None
        boundaries = asyncio.run(tts(sc['narration'], voice))
        clips.append(render_clip(sc, story['cast'], voice, OUT / f"c{i}.mp4",
                                 duration(voice), scenery=scenery, boundaries=boundaries))
    print("4/4 Assembling...")
    final = assemble(clips)
    tags = " ".join(h if h.startswith("#") else "#" + h for h in story["hashtags"])
    meta = {"title": story["title"][:95], "description": f"{story['description']}\n\n{tags} #Shorts",
            "tags": [h.lstrip("#") for h in story["hashtags"]], "video": str(final)}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    seconds = duration(final)
    if not 60 <= seconds <= 90:
        print(f"  Video duration {seconds:.1f}s is outside the 60–90s target", file=sys.stderr)
    if story['title'] not in used:
        used.append(story["title"])
    hist.write_text(json.dumps(used, ensure_ascii=False, indent=1), "utf-8")
    print(f"Done: {final} ({seconds:.0f}s)")


if __name__ == "__main__":
    main()
