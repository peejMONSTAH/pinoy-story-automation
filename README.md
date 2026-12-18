# Pinoy Story Shorts

Every day at **6:00 PM Manila**, GitHub Actions does the following:

1. **Hook + story:** Gemini writes an original Tagalog moral-lesson story, 7–9 scenes, with a reusable cast, speakers, expressions, gestures, and camera directions. It checks `history.json` for recent titles.
2. **Visuals:** original layered cartoon characters keep their skin, clothes, hair, age, and glasses across every scene. Five built-in sets cover a home, street, clinic, school, and garden.
3. **Voice:** Tagalog narration with `edge-tts` (`fil-PH-BlessicaNeural` / `fil-PH-AngeloNeural`).
4. **Animation:** characters blink, move their mouths with the speech audio, gesture, and walk. Wide shots alternate with speaker close-ups. Captions use speech word timestamps. The renderer outputs 1080×1920 video at 24 fps and mixes optional music.
5. **Post:** uploads to YouTube as **Private** and to your Facebook Page as **Unpublished**, so you can review it first. The MP4 is also kept as a run artifact for 14 days.

## Setup (about 20 min)

1. Create a new GitHub repo and push this folder (public repos get unlimited free Actions minutes).
2. Optional: add royalty-free sad piano `.mp3` files to `assets/music/` (for example from the YouTube Audio Library).
3. **Settings → Secrets and variables → Actions**, then add:

| Secret | Where to get it |
|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `POLLINATIONS_API_KEY` (optional) | [Pollinations dashboard](https://enter.pollinations.ai/) for the authenticated image endpoint |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | Run `python pipeline/get_youtube_token.py` once on your PC (instructions are in the file) |
| `FB_PAGE_ID`, `FB_PAGE_TOKEN` | Meta for Developers → app → Graph API Explorer → long-lived **Page** token with `pages_manage_posts`, `pages_read_engagement`, `publish_video` |

4. Open **Actions → Daily Pinoy Story Short → Run workflow**. Leave **Upload the rendered video to configured platforms** unchecked for your first run. Download the video from the run’s **Artifacts** section.
5. For a manual draft upload, run the workflow with the upload option checked. Scheduled runs attempt draft uploads to each platform with credentials. If a run uploads to one platform before the other fails, check the successful platform before rerunning to avoid a duplicate.
6. When you're happy with the quality, change `PUBLISH_MODE: draft` to `public` in `.github/workflows/daily.yml`.

For generated scenery, set the Actions variable `GENERATED_BACKGROUNDS` to `true`. Add `POLLINATIONS_API_KEY` for the authenticated endpoint, or set `IMAGE_MODEL` to a supported Gemini image model such as `gemini-3.1-flash-image`. With neither configured, scenery requests use Pollinations Free API Classic at least 46 seconds apart. Failed image requests fall back to built-in scenery. Check your provider’s pricing before enabling generated scenery. [Pollinations API](https://github.com/pollinations/pollinations/blob/main/gen.pollinations.ai/src/docs/quick-start.md) · [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)

## Tweak

- Story prompt and art style: `STORY_PROMPT` / `STYLE` in `pipeline/run.py`
- Character drawing, motion, set design and caption styling live in `pipeline/animation.py`. Mouth movement follows audio volume. It uses a small set of poses and expressions, so complex physical interactions need additional animation work.
- The bundled `worker` rig uses generated layered artwork for one young adult male with swept brown hair and a teal work shirt. Other characters use the configurable `cartoon` rig. Street scenes use the detailed neighborhood artwork in `assets/animation`. Scene fields `camera` and `caption_style` control a gentle push and outlined captions.
- Try the artwork sample with `python pipeline/run.py --story assets/animation/sample-story.json`. It renders a short scene with live Tagalog speech. Artwork generation prompts are recorded in `assets/animation/prompts.md`.
- Render an existing story with `python pipeline/run.py --story path/to/story.json`. Stories from the previous version receive a default cartoon narrator. Python dependencies and FFmpeg/FFprobe must be installed. Existing audio is regenerated with timed captions.
- Set `TTS_VOICE`, `TEXT_MODEL`, or `IMAGE_MODEL` under **Settings → Secrets and variables → Actions → Variables**. For local runs, set them as environment variables.
- Time: edit the cron in `daily.yml` (it is in UTC; Manila = UTC+8).

> Note: new YouTube API projects that haven't been audited may have uploads locked to private. That is fine for draft mode. Apply for the audit before switching to public.
