#!/usr/bin/env python3
"""Autonomous 12-hour AI Supergroup Studio Runner ($0/month stack).

1. Uses OpenRouter :free models (no credit card required) for a 4-model songwriting
   and banter session that reacts to previous tracks and Dmitry's producer notes.
2. Renders a real studio-quality song WITH REAL VOCALS using Hugging Face's free
   ZeroGPU Space for ACE-Step v1.5 (with fallback to ACE-Step v1) via gradio_client.
3. Converts audio to compact MP3 (via ffmpeg) under tracks/ and updates catalog.json
   for the GitHub Pages Studio Player.
"""
from __future__ import annotations

import base64
import datetime
import tempfile
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
from typing import Any

import requests
from gradio_client import Client

REPO_ROOT = pathlib.Path(".").resolve()
TRACKS_DIR = REPO_ROOT / "tracks"
CATALOG_PATH = REPO_ROOT / "catalog.json"
MAX_TRACKS = 30

# Free $0 OpenRouter models (verified Dec 2026) with universal openrouter/free fallback
FREE_MODELS = {
    "vocals": "google/gemma-4-31b-it:free",
    "guitar": "nvidia/nemotron-3-ultra-550b-a55b:free",
    "bass": "google/gemma-4-26b-a4b-it:free",
    "drums": "baidu/ernie-5.5-flash-preview:free",
    "fallback": "openrouter/free",
}

BANDS = [
    {
        "id": "band_iron_marrow",
        "short_id": "iron_marrow",
        "name": "IRON MARROW",
        "genre": "90s Seattle Dark Grunge / Sludge Funk-Metal",
        "style_tags_base": "90s grunge metal, dark heavy alternative rock, gritty brooding male lead vocals with eerie minor harmonies, drop D distorted electric guitar riffs, slap funk-metal bass, thunderous cavernous live rock drums, raw analog studio mix",
        "bpm_range": (82, 114),
        "keys": ["Drop D Minor", "C# Minor", "G Doom Blues"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Layne Staley Archetype", "flaw": "brooding, poetic, hates fake positivity"},
            {"slot": "Lead Guitar", "archetype": "Zakk Wylde Archetype", "flaw": "cranks gain to 11, loves pinch harmonics, calls everyone brother"},
            {"slot": "Bass", "archetype": "Les Claypool Archetype", "flaw": "refuses simple root notes, sneaks weird funk grooves into heavy riffs"},
            {"slot": "Drums", "archetype": "John Bonham Archetype", "flaw": "obsessed with heavy behind-the-beat pocket, volcanic temper"},
        ],
    },
    {
        "id": "band_clockwork_asylum",
        "short_id": "clockwork_asylum",
        "name": "CLOCKWORK ASYLUM",
        "genre": "Avant-Garde Funk-Metal & Experimental Rock",
        "style_tags_base": "experimental funk metal, avant-garde hard rock, theatrical manic male rock vocals shifting from croon to scream, kill-switch staccato electric guitar, explosive slap bass, chaotic energetic rock drums",
        "bpm_range": (108, 136),
        "keys": ["E Phrygian", "F# Industrial", "A Harmonic Minor"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Mike Patton Archetype", "flaw": "unpredictable genre chaos, theatrical mood swings"},
            {"slot": "Lead Guitar", "archetype": "Tom Morello Archetype", "flaw": "obsessed with kill-switch stutters and protest riffs"},
            {"slot": "Bass", "archetype": "Flea Archetype", "flaw": "hyperactive slap-bass chaos, zero impulse control"},
            {"slot": "Drums", "archetype": "Keith Moon Archetype", "flaw": "explosive tom fills everywhere, hates steady restraint"},
        ],
    },
    {
        "id": "band_zion_static",
        "short_id": "zion_static",
        "name": "ZION STATIC (REGGAE)",
        "genre": "Roots & Dub Reggae",
        "style_tags_base": "authentic Jamaican roots reggae, warm soulful male reggae lead vocals with dub tape echo, crisp clean offbeat skank electric guitar chops, deep round warm sub-bass, classic one-drop kick and rimshot drums, spring reverb, analog Kingston dub studio",
        "bpm_range": (70, 84),
        "keys": ["A Minor", "G Minor", "D Minor"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Bob Marley Archetype", "flaw": "demands spiritual weight and soulful unity in every chorus"},
            {"slot": "Lead Guitar", "archetype": "Peter Tosh Archetype", "flaw": "fiercely militant, insists on razor-clean offbeat skank"},
            {"slot": "Bass", "archetype": "Aston Family Man Barrett Archetype", "flaw": "turns down anyone overplaying, obsessed with deep sub-bass pocket"},
            {"slot": "Drums", "archetype": "Carlton Barrett Archetype", "flaw": "stops playing if anyone rushes past 82 BPM or misses the one-drop"},
        ],
    },
]


def load_catalog() -> dict[str, Any]:
    if CATALOG_PATH.exists():
        try:
            return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"updatedAt": "", "tracks": []}


def pick_band(catalog: dict[str, Any], requested: str) -> dict[str, Any]:
    req = (requested or "auto").strip().lower()
    if req != "auto":
        for b in BANDS:
            if req in (b["id"].lower(), b["short_id"].lower(), b["name"].lower()):
                return b
    # Rotate bands based on total tracks cut so every band gets fresh songs
    idx = len(catalog.get("tracks", [])) % len(BANDS)
    return BANDS[idx]


def call_openrouter_free(prompt: str, system: str, model: str, api_key: str) -> str:
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": "AI Supergroup Auto-Studio",
    }
    for m in (model, FREE_MODELS["fallback"]):
        try:
            resp = requests.post(
                url,
                headers=headers,
                json={
                    "model": m,
                    "temperature": 0.95,
                    "max_tokens": 700,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=45,
            )
            if resp.ok:
                data = resp.json()
                text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if text.strip():
                    return text.strip()
        except Exception as exc:
            print(f"[OpenRouter] {m} failed: {exc}", file=sys.stderr)
    return ""


STORY_SEEDS = {
    "iron_marrow": [
        "driving past the house you grew up in and seeing strangers on the porch",
        "working the graveyard shift at a dying mill while trying to outrun old habits",
        "two old friends who stopped talking after a dumb argument years ago",
        "winter rolling into a quiet coastal town after everyone leaves",
        "leaving a voicemail for someone you know will never call back",
        "sitting in a parked truck in the rain before walking through the front door",
    ],
    "clockwork_asylum": [
        "stuck in dead-stop highway traffic while a billboard tells you to relax",
        "an insomniac pacing the kitchen at 4 AM arguing with his own reflection",
        "a small-town con man selling miracle cures to a room full of skeptics",
        "watching a fancy dinner party fall apart over one honest sentence",
    ],
    "zion_static": [
        "neighbors sharing hot food and laughter on the porch after a storm cuts the power",
        "working hard all week for thin wages and finding real peace on Friday night",
        "teaching a young kid how to stand tall without carrying bitterness",
        "walking home at dusk after a long rain, thankful to still be breathing",
    ],
}

BANNED_CLICHES = (
    "neon, static, cathode, shadows, chains, kingdom, copper wire, marrow, "
    "echoes, embers, ashes, abyss, void, phantom, concrete jungle, broken glass, "
    "digital, machine, monolith, cathedral, altar, venom"
)


def write_song_session(band: dict[str, Any], catalog: dict[str, Any], producer_note: str) -> dict[str, Any]:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    prev_titles = [t.get("title", "") for t in catalog.get("tracks", []) if t.get("bandId") == band["id"]][:8]
    bpm = random.randint(*band["bpm_range"])
    key = random.choice(band["keys"])
    story_seed = random.choice(STORY_SEEDS.get(band["short_id"], STORY_SEEDS["iron_marrow"]))

    if api_key:
        roster_desc = "\n".join(f"- {m['slot']}: {m['archetype']} ({m['flaw']})" for m in band["members"])

        # PASS 1: Grounded Human Story Draft (Anti-Cliché, Singable Meter)
        draft_system = (
            f"You are an acclaimed human songwriter writing for the band '{band['name']}' ({band['genre']}).\n"
            f"Members:\n{roster_desc}\n"
            "SONGWRITING RULES (STRICT):\n"
            "1. Tell a REAL, specific, emotionally honest human story with everyday concrete details (a cold cup of coffee, a screen door slamming, a missed call, salt on boots, rain on the windshield).\n"
            f"2. NEVER use generic AI buzzwords or goth/sci-fi clichés. STRICTLY BANNED WORDS: {BANNED_CLICHES}.\n"
            "3. SINGABLE FLOW & METER: Keep every lyric line short and natural to sing (6 to 9 syllables per line). Use natural conversational phrasing and subtle slant rhymes—NEVER forced or cheesy nursery-rhyme couplets.\n"
            "4. Give the Chorus a simple, memorable, emotionally true 2-to-4 line hook that sticks in your head.\n"
            "Return ONLY valid JSON with keys: "
            '{"title":"SHORT NATURAL SONG TITLE","bpm":92,"key":"Drop D Minor",'
            '"styleTags":"comma-separated music production & vocal delivery tags for ACE-Step",'
            '"lyrics":"Full lyrics using [Intro], [Verse 1], [Chorus], [Verse 2], [Chorus], [Bridge], [Outro] (14-20 short singable lines)",'
            '"banter":[{"who":"Member Name","text":"1-2 punchy in-character sentences about the song meaning and groove"}]}'
        )
        draft_user = (
            f"Story theme to write about: {story_seed}.\n"
            f"Target ~{bpm} BPM in {key}. Avoid repeating previous titles: {prev_titles or 'None yet'}.\n"
            f"Producer Dmitry note: {producer_note or 'Make the lyrics genuinely meaningful, human, and natural to sing—no buzzword soup.'}"
        )
        raw_draft = call_openrouter_free(draft_user, draft_system, FREE_MODELS["vocals"], api_key)

        # PASS 2: Lyric-Doctor Rewrite (Cuts clichés, tightens rhythm & flow)
        if raw_draft:
            polish_system = (
                "You are a ruthless veteran rock/reggae lyric editor and record producer. "
                "Your job is to take a draft song JSON and make the lyrics sound like a REAL classic human-written song—never AI-generated.\n"
                "Checklist:\n"
                f"- Cut ANY banned buzzwords ({BANNED_CLICHES}) or abstract nonsense.\n"
                "- Shorten any mouthful line over 10 syllables so a singer can breathe and phrase it naturally on beat.\n"
                "- Make sure Verse 1 sets a concrete scene, the Chorus delivers an honest emotional punch, and Verse 2 advances the story instead of repeating Verse 1.\n"
                "- Preserve the exact JSON structure and return ONLY valid JSON."
            )
            polish_user = f"Polish and tighten these lyrics so they have real flow and meaning:\n{raw_draft}"
            raw_final = call_openrouter_free(polish_user, polish_system, FREE_MODELS["guitar"], api_key) or raw_draft
            match = re.search(r"\{[\s\S]*\}", raw_final) or re.search(r"\{[\s\S]*\}", raw_draft)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                    if parsed.get("title") and parsed.get("lyrics"):
                        parsed.setdefault("bpm", bpm)
                        parsed.setdefault("key", key)
                        parsed["styleTags"] = f"{band['style_tags_base']}, {parsed.get('styleTags', '')}".strip(", ")
                        parsed.setdefault("banter", [])
                        print(f"[SongSession] Two-pass lyrics completed for '{parsed['title']}'", flush=True)
                        return parsed
                except Exception as exc:
                    print(f"[SongSession] JSON parse fallback: {exc}", file=sys.stderr)

    # Grounded human-story fallback (zero buzzwords) if OpenRouter is unavailable
    is_reggae = band["short_id"] == "zion_static"
    if is_reggae:
        title = "FRIDAY PORCH LIGHT"
        lyrics = (
            "[Intro - warm one-drop rimshot and clean offbeat guitar]\n\n"
            "[Verse 1 - warm soulful roots vocal]\n"
            "Five long days under a heavy sun\n"
            "Counting every dollar till the week is done\n"
            "Screen door swings and the kettle starts to sing\n"
            "Funny how a quiet night fixes everything\n\n"
            "[Chorus - soulful roots harmonies]\n"
            "Leave the worries by the front gate\n"
            "We are still standing, never too late\n"
            "Pass the plate around the porch light\n"
            "Everything is gonna be alright\n\n"
            "[Verse 2]\n"
            "Old man laughing at the radio news\n"
            "Kids barefoot dancing out of their shoes\n"
            "Rain rolls off the roof into the yard\n"
            "Good hearts stay soft even when times get hard\n\n"
            "[Chorus]\n"
            "Leave the worries by the front gate\n"
            "We are still standing, never too late\n\n"
            "[Outro - fading dub bass and spring reverb]"
        )
    else:
        title = "EMPTY DRIVEWAY"
        lyrics = (
            "[Intro - heavy drop D riff and slow cavernous drums]\n\n"
            "[Verse 1 - gritty brooding male vocal]\n"
            "I drove past our old street at two AM\n"
            "Someone painted the front porch blue again\n"
            "Your rusted Ford is gone from the gravel drive\n"
            "Funny how a house forgets who lived inside\n\n"
            "[Chorus - soaring dark minor harmonies]\n"
            "I still keep your number in my phone\n"
            "Just in case I ever make it home\n"
            "All the words we never meant to say\n"
            "Still follow me down every highway\n\n"
            "[Instrumental Break - gritty bass groove and weeping guitar solo]\n\n"
            "[Verse 2]\n"
            "Coffee gone cold on the dashboard tray\n"
            "Radio playing songs from yesterday\n"
            "I swore I was done looking in the glass\n"
            "Hard to outrun the things that never pass\n\n"
            "[Chorus]\n"
            "I still keep your number in my phone\n"
            "Just in case I ever make it home\n\n"
            "[Outro - fading feedback and low snare roll]"
        )
    return {
        "title": title,
        "bpm": bpm,
        "key": key,
        "styleTags": f"{band['style_tags_base']}, {bpm} bpm, {key}",
        "lyrics": lyrics,
        "banter": [
            {"who": band["members"][0]["archetype"], "text": f"No fake poetry on '{title}'—just a real story everybody's lived through."},
            {"who": band["members"][3]["archetype"], "text": f"Keep the pocket wide at {bpm} BPM so every word actually lands."},
        ],
    }


def extract_audio_path(result: Any) -> str | None:
    if isinstance(result, str):
        if os.path.exists(result):
            return result
        if result.startswith("data:audio/") and ";base64," in result:
            header, b64_data = result.split(";base64,", 1)
            ext = ".wav" if "wav" in header else ".mp3"
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
            tmp.write(base64.b64decode(b64_data))
            tmp.close()
            print(f"[ACE-Step] Decoded base64 audio ({os.path.getsize(tmp.name)} bytes) -> {tmp.name}", flush=True)
            return tmp.name
        if result.startswith(("http://", "https://")):
            r = requests.get(result, timeout=120)
            if r.ok and len(r.content) > 1000:
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
                tmp.write(r.content)
                tmp.close()
                return tmp.name
    if isinstance(result, dict):
        for k in ("path", "url", "name"):
            v = result.get(k)
            found = extract_audio_path(v)
            if found:
                return found
    if isinstance(result, (list, tuple)):
        for item in result:
            found = extract_audio_path(item)
            if found:
                return found
    return None


def render_audio_via_acestep(style_tags: str, lyrics: str, duration_sec: int = 75, seed: int = -1) -> pathlib.Path | None:
    """Render real-vocal studio audio for $0 via Hugging Face ZeroGPU ACE-Step Spaces."""
    hf_token = os.environ.get("HF_TOKEN", "").strip() or None

    # Primary verified ZeroGPU Space: victor/ace-step-jam (/generate, 8-step turbo)
    try:
        print("[ACE-Step] Connecting to primary free HF ZeroGPU Space: victor/ace-step-jam ...", flush=True)
        client = Client("victor/ace-step-jam", token=hf_token, httpx_kwargs={"timeout": 300})
        print("[ACE-Step] Calling victor/ace-step-jam /generate ...", flush=True)
        result = client.predict(
            prompt=style_tags,
            lyrics=lyrics,
            audio_duration=float(duration_sec),
            infer_step=8,
            guidance_scale=7.0,
            seed=seed,
            lora_name_or_path="",
            lora_weight=0.8,
            api_name="/generate",
        )
        audio_file = extract_audio_path(result)
        if audio_file:
            print(f"[ACE-Step] Rendered audio successfully via victor/ace-step-jam: {audio_file}", flush=True)
            return pathlib.Path(audio_file)
    except Exception as exc:
        print(f"[ACE-Step] victor/ace-step-jam failed: {exc}", file=sys.stderr, flush=True)

    # Secondary fallback Spaces
    for space_id in ("ACE-Step/Ace-Step-v1.5", "ACE-Step/ACE-Step"):
        print(f"[ACE-Step] Connecting to fallback HF Space: {space_id} ...", flush=True)
        try:
            client = Client(space_id, token=hf_token, httpx_kwargs={"timeout": 300})
            api_info = client.view_api(return_format="dict")
            named = api_info.get("named_endpoints", {})
            bad_words = ("repaint", "edit", "extend", "retake", "cover", "lora", "sample")
            candidates = []
            for ep_name, ep_spec in named.items():
                ep_low = ep_name.lower()
                if any(b in ep_low for b in bad_words):
                    continue
                params = [p.get("parameter_name", "").lower() for p in ep_spec.get("parameters", [])]
                if any("lyric" in x for x in params) and any(k in x for x in params for k in ("prompt", "caption", "tag")):
                    score = 10 if ("text2music" in ep_low or "generate" in ep_low or ep_low == "/__call__") else 0
                    candidates.append((score, ep_name, ep_spec))
            if not candidates:
                continue
            candidates.sort(key=lambda x: x[0], reverse=True)
            _, ep_name, ep_spec = candidates[0]
            kwargs: dict[str, Any] = {}
            for p in ep_spec.get("parameters", []):
                pname = p.get("parameter_name", "")
                low = pname.lower()
                if low in ("lyrics", "lyric", "text2music_lyrics") or ("lyric" in low and "scale" not in low and "erg" not in low):
                    kwargs[pname] = lyrics
                elif low in ("prompt", "caption", "tags", "text2music_prompt") or (any(k in low for k in ("prompt", "caption", "tag")) and "scale" not in low and "erg" not in low):
                    kwargs[pname] = style_tags
                elif "duration" in low:
                    kwargs[pname] = float(duration_sec)
                elif "lora" in low and "name" in low:
                    kwargs[pname] = "none"
            print(f"[ACE-Step] Calling {space_id} {ep_name} ...", flush=True)
            result = client.predict(api_name=ep_name, **kwargs)
            audio_file = extract_audio_path(result)
            if audio_file:
                print(f"[ACE-Step] Rendered audio successfully via {space_id}: {audio_file}", flush=True)
                return pathlib.Path(audio_file)
        except Exception as exc:
            print(f"[ACE-Step] {space_id} failed: {exc}", file=sys.stderr, flush=True)

    return None


def transcode_to_mp3(src_audio: pathlib.Path, dest_mp3: pathlib.Path) -> pathlib.Path:
    dest_mp3.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg"):
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(src_audio), "-codec:a", "libmp3lame", "-b:a", "160k", str(dest_mp3)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return dest_mp3
    shutil.copy2(src_audio, dest_mp3)
    return dest_mp3


def main() -> int:
    TRACKS_DIR.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog()
    band = pick_band(catalog, os.environ.get("BAND_ID", "auto"))
    producer_note = os.environ.get("PRODUCER_NOTE", "").strip()

    print(f"[Studio] Starting autonomous session for {band['name']} ...")
    session = write_song_session(band, catalog, producer_note)
    print(f"[Studio] Track written: {session['title']} ({session['bpm']} BPM, {session['key']})")

    seed = random.randint(10000, 99999999)
    raw_audio = render_audio_via_acestep(session["styleTags"], session["lyrics"], duration_sec=75, seed=seed)
    if not raw_audio:
        print("[Studio] Free HF ZeroGPU Space was busy or rate-limited. Exiting cleanly without corrupting catalog.", file=sys.stderr)
        return 1

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M")
    slug = re.sub(r"[^a-z0-9]+", "_", f"{band['short_id']}_{session['title'].lower()}").strip("_")
    mp3_name = f"{stamp}_{slug}.mp3"
    mp3_path = transcode_to_mp3(raw_audio, TRACKS_DIR / mp3_name)

    entry = {
        "id": f"trk_{stamp}_{random.randint(100, 999)}",
        "bandId": band["id"],
        "bandName": band["name"],
        "genre": band["genre"],
        "title": session["title"],
        "bpm": session["bpm"],
        "key": session["key"],
        "styleTags": session["styleTags"],
        "lyrics": session["lyrics"],
        "banter": session["banter"],
        "producerNote": producer_note,
        "audioUrl": f"tracks/{mp3_path.name}",
        "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "seed": seed,
        "durationSec": 75,
        "engine": "Free OpenRouter + HF ZeroGPU ACE-Step v1.5",
    }

    tracks = [entry] + catalog.get("tracks", [])
    # Prune oldest tracks beyond MAX_TRACKS to keep repo light
    for old in tracks[MAX_TRACKS:]:
        old_file = REPO_ROOT / old.get("audioUrl", "")
        if old_file.is_file():
            old_file.unlink(missing_ok=True)

    catalog["updatedAt"] = entry["createdAt"]
    catalog["tracks"] = tracks[:MAX_TRACKS]
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    print(f"[Studio] Published {entry['title']} -> {entry['audioUrl']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
