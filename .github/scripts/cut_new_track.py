#!/usr/bin/env python3
"""Autonomous AI Supergroup Studio Runner ($0/month stack) with Backend Band Journal.

- Maintains `band_journal.json` so every band remembers its past sessions, critiques
  its own previous takes, and pushes into genuinely new musical directions each session.
- Draws songwriting craft from real legends (proverbial roots clarity for Reggae,
  stark poetic minimalism for dark grunge, razor-sharp wit for avant-funk).
- Renders real 75-second studio MP3s with singing via free HF ZeroGPU `victor/ace-step-jam`.
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

import requests
from gradio_client import Client

REPO_ROOT = pathlib.Path(".").resolve()
TRACKS_DIR = REPO_ROOT / "tracks"
CATALOG_PATH = REPO_ROOT / "catalog.json"
JOURNAL_PATH = REPO_ROOT / "band_journal.json"
MAX_TRACKS = 30

FREE_MODEL_CHAIN = [
    "openrouter/free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "google/gemma-4-26b-a4b-it:free",
    "baidu/ernie-5.5-flash-preview:free",
]

BANDS = [
    {
        "id": "band_iron_marrow",
        "short_id": "iron_marrow",
        "name": "IRON MARROW",
        "genre": "Dark Alternative Grunge / Sludge Funk-Metal",
        "style_tags_base": "90s Seattle grunge rock, heavy alternative metal, raw brooding male lead vocals with haunting stacked minor harmonies, drop D distorted guitar, gritty bass groove, cavernous live rock drums, warm analog tape",
        "sonic_directions": [
            "slow hypnotic acoustic-to-electric grunge dirge with haunting dual vocal harmonies",
            "mid-tempo funk-sludge groove with elastic slap bass locking onto heavy swung drums",
            "driving heavy desert-rock stomp with roaring fuzz guitar and anthemic dark chorus",
            "brooding stripped-down blues-metal ballad that erupts into a thunderous finale",
            "tense odd-meter psychedelic rock jam with swirling guitar feedback and stark vocals",
        ],
        "lyric_craft": (
            "Channel the stark, haunting minimalism of Layne Staley & Jerry Cantrell (Alice in Chains) "
            "and the primal weight of Robert Plant / Chris Cornell: short, devastatingly honest lines "
            "(4 to 8 words), dark irony, zero melodramatic filler, and a chorus built around one "
            "unforgettable, deeply human refrain."
        ),
        "bpm_range": (78, 118),
        "keys": ["Drop D Minor", "C# Minor", "G Minor", "E Minor"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Layne Staley Archetype"},
            {"slot": "Lead Guitar", "archetype": "Zakk Wylde Archetype"},
            {"slot": "Bass", "archetype": "Les Claypool Archetype"},
            {"slot": "Drums", "archetype": "John Bonham Archetype"},
        ],
    },
    {
        "id": "band_clockwork_asylum",
        "short_id": "clockwork_asylum",
        "name": "CLOCKWORK ASYLUM",
        "genre": "Avant-Garde Funk-Metal & Experimental Rock",
        "style_tags_base": "experimental funk metal, avant-garde alternative rock, expressive theatrical male vocals shifting from smooth croon to gritty bark, syncopated electric guitar riffs, punchy slap bass, explosive live drums",
        "sonic_directions": [
            "frantic high-energy funk-punk riot with staccato guitar and manic vocal switches",
            "creepy noir cabaret-metal groove with walking bass and theatrical crooned verses",
            "industrial-funk protest anthem with tight rhythmic chugs and chant-along chorus",
            "syncopated jazz-metal jam with sudden tempo drops and wild drum fills",
        ],
        "lyric_craft": (
            "Channel the razor-sharp dark wit and fearless vocal phrasing of Mike Patton (Faith No More) "
            "and Zack de la Rocha: biting satire, unexpected imagery, punchy rhythmic cadences, "
            "and zero clichés."
        ),
        "bpm_range": (102, 136),
        "keys": ["E Phrygian", "F# Minor", "A Minor"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Mike Patton Archetype"},
            {"slot": "Lead Guitar", "archetype": "Tom Morello Archetype"},
            {"slot": "Bass", "archetype": "Flea Archetype"},
            {"slot": "Drums", "archetype": "Keith Moon Archetype"},
        ],
    },
    {
        "id": "band_zion_static",
        "short_id": "zion_static",
        "name": "ZION STATIC (REGGAE)",
        "genre": "Roots & Dub Reggae",
        "style_tags_base": "authentic Jamaican roots reggae, soulful warm male reggae lead vocals with organic harmony backing, crisp clean offbeat skank electric guitar, deep round warm sub-bass, classic one-drop kick and cross-stick rimshot, analog Kingston spring reverb",
        "sonic_directions": [
            "classic soulful 70s Kingston roots reggae one-drop with warm organ bubble and heartfelt chorus",
            "militant steppers reggae riddim with hypnotic driving bassline and brass horn stabs",
            "spacious late-night dub reggae with heavy tape delay, deep sub-bass drops, and chant vocals",
            "uplifting acoustic-roots campfire reggae with gentle percussion and sing-along harmonies",
            "rocksteady-infused lovers-roots groove with sweet melodic bass and crisp guitar skank",
        ],
        "lyric_craft": (
            "Channel the timeless, proverbial soul and clarity of Bob Marley, Peter Tosh, and Burning Spear: "
            "speak universal truths about resilience, unity, freedom, and everyday human dignity in simple, "
            "poetic, rhythmic lines that feel like old wisdom you can sing by heart—natural call-and-response "
            "refrains, warm cadence, zero stiff storytelling filler."
        ),
        "bpm_range": (68, 86),
        "keys": ["A Minor", "G Minor", "D Minor", "C Major"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Bob Marley Archetype"},
            {"slot": "Lead Guitar", "archetype": "Peter Tosh Archetype"},
            {"slot": "Bass", "archetype": "Aston Family Man Barrett Archetype"},
            {"slot": "Drums", "archetype": "Carlton Barrett Archetype"},
        ],
    },
    {
        "id": "band_mudhollow",
        "short_id": "mudhollow",
        "name": "MUDHOLLOW (GRUNGE)",
        "genre": "90s Seattle Grunge & Heavy Alternative",
        "style_tags_base": "authentic 1992 Seattle grunge rock, quiet-loud dynamic shifts, soaring gravelly Chris Cornell style male lead vocals with dark minor vocal harmonies, heavy drop-D fuzz distorted electric guitar riffs, melodic fuzzy punk-grunge bass, thunderous live garage rock drums, raw analog tape production",
        "sonic_directions": [
            "quiet-loud Seattle grunge anthem with clean chorus-drenched verse erupting into towering fuzz guitar chorus",
            "slow rain-soaked drop-D acoustic-to-electric dirge with haunting stacked minor vocal harmonies",
            "brooding odd-meter 5/4 Soundgarden-style heavy rock groove with soaring gravelly chorus",
            "raw high-energy 1991 Pacific Northwest punk-grunge garage stomper with thunderous snare cracks",
            "stripped-down late-night unplugged grunge ballad with raw acoustic guitar and aching vocal delivery",
        ],
        "lyric_craft": (
            "Channel the raw, aching honesty of Chris Cornell (Soundgarden), Kurt Cobain (Nirvana), "
            "and Jerry Cantrell (Alice in Chains): vivid Pacific Northwest everyday imagery (rain on "
            "windshields, rusted keys, cheap motel neon, cracked pavement), quiet vulnerable verse lines "
            "that erupt into a cathartic, unforgettable chorus hook. Zero corporate buzzwords, zero clichés."
        ),
        "bpm_range": (76, 122),
        "keys": ["Drop D Minor", "C# Minor", "E Minor", "A Minor"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Chris Cornell Archetype"},
            {"slot": "Lead Guitar", "archetype": "Jerry Cantrell Archetype"},
            {"slot": "Bass", "archetype": "Krist Novoselic Archetype"},
            {"slot": "Drums", "archetype": "Dave Grohl Archetype"},
        ],
    },
]


BANNED_CLICHES = (
    "neon, static, cathode, shadows, chains, kingdom, copper wire, marrow, echoes, embers, "
    "ashes, abyss, void, phantom, concrete jungle, broken glass, digital, machine, monolith, "
    "cathedral, altar, venom, porch light, rusted Ford, cold coffee, counting quarters"
)


def load_json(path: pathlib.Path, default: dict[str, Any]) -> dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def pick_band(catalog: dict[str, Any], requested: str) -> dict[str, Any]:
    req = (requested or "auto").strip().lower()
    if req != "auto":
        for b in BANDS:
            if req in (b["id"].lower(), b["short_id"].lower(), b["name"].lower()):
                return b
    idx = len(catalog.get("tracks", [])) % len(BANDS)
    return BANDS[idx]


def call_openrouter_free(prompt: str, system: str, api_key: str) -> str:
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": "AI Supergroup Auto-Studio",
    }
    for m in FREE_MODEL_CHAIN:
        try:
            resp = requests.post(
                url,
                headers=headers,
                json={
                    "model": m,
                    "temperature": 0.95,
                    "max_tokens": 900,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=50,
            )
            if resp.ok:
                data = resp.json()
                text = (data.get("choices", [{}])[0].get("message", {}).get("content") or "")
                if text.strip():
                    print(f"[OpenRouter] Success via {m}", flush=True)
                    return text.strip()
            else:
                print(f"[OpenRouter] {m} HTTP {resp.status_code}: {resp.text[:140]}", file=sys.stderr, flush=True)
        except Exception as exc:
            print(f"[OpenRouter] {m} error: {exc}", file=sys.stderr, flush=True)
    return ""


def write_song_session(
    band: dict[str, Any],
    catalog: dict[str, Any],
    journal: dict[str, Any],
    producer_note: str,
) -> dict[str, Any]:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    band_entries = journal.get("bands", {}).get(band["id"], [])
    prev_titles = [t.get("title", "") for t in catalog.get("tracks", []) if t.get("bandId") == band["id"]][:10]
    last_directions = [e.get("sonicDirection", "") for e in band_entries[:3]]

    # Pick a fresh sonic direction the band has NOT used recently
    fresh_dirs = [d for d in band["sonic_directions"] if d not in last_directions] or band["sonic_directions"]
    chosen_direction = random.choice(fresh_dirs)
    bpm = random.randint(*band["bpm_range"])
    key = random.choice(band["keys"])
    session_num = len(band_entries) + 1

    journal_summary = "\n".join(
        f"- Session #{e.get('session')}: '{e.get('title')}' ({e.get('sonicDirection')}) -> Next goal: {e.get('nextGoal')}"
        for e in band_entries[:4]
    ) or "First recorded studio session — establish an unforgettable debut sound."

    if not api_key:
        print("[OpenRouter] WARNING: OPENROUTER_API_KEY secret is empty! Add it in GitHub Secrets for live AI lyrics.", file=sys.stderr, flush=True)
    else:
        # PASS 1: Band Evolution + Master-Craft Songwriting
        draft_system = (
            f"You are the creative songwriting room for '{band['name']}' ({band['genre']}).\n"
            f"LYRIC CRAFT MANDATE: {band['lyric_craft']}\n"
            "STRICT QUALITY RULES:\n"
            "1. Write lyrics that genuinely deserve to be sung out loud—deep, memorable, rhythmic, and emotionally true.\n"
            f"2. STRICTLY BANNED WORDS/CLICHÉS: {BANNED_CLICHES}.\n"
            "3. Keep lines concise and musical (4 to 9 syllables per line) with strong rhythm and a haunting or uplifting Chorus refrain that repeats cleanly.\n"
            "4. Also write a candid 2-sentence Band Journal Note reflecting on what you pushed forward in this session and what new sonic territory you want to explore next.\n"
            "Return ONLY valid JSON:\n"
            '{"title":"SHORT ICONIC TITLE","bpm":84,"key":"A Minor",'
            '"styleTags":"detailed ACE-Step musical & vocal production tags",'
            '"lyrics":"Full lyrics with [Intro], [Verse 1], [Chorus], [Instrumental Break], [Verse 2], [Chorus], [Outro]",'
            '"journalReflection":"What the band experimented with today and what worked",'
            '"nextGoal":"Specific new musical idea/direction for the next session",'
            '"banter":[{"who":"Member","text":"1 punchy in-character sentence"}]}'
        )
        draft_user = (
            f"Session #{session_num} Sonic Direction: {chosen_direction}.\n"
            f"Target ~{bpm} BPM in {key}. Never repeat previous titles: {prev_titles or 'None'}.\n"
            f"Band's Past Studio Journal:\n{journal_summary}\n"
            f"Producer Dmitry Note: {producer_note or 'Push your sound forward—make something genuinely iconic, fresh, and deeply musical.'}"
        )
        raw_draft = call_openrouter_free(draft_user, draft_system, api_key)

        if raw_draft:
            # PASS 2: Master Lyric Editor (cuts weak lines, elevates poetic punch & singability)
            polish_system = (
                "You are a Grammy-level lyric editor. Take this draft song JSON and elevate the lyrics from 'okay' to genuinely memorable.\n"
                f"- Follow this exact lyrical standard: {band['lyric_craft']}\n"
                f"- Delete any banned clichés ({BANNED_CLICHES}) or awkward word-garbage.\n"
                "- Make the Chorus unforgettable, simple, and deeply singable.\n"
                "- Return ONLY valid JSON preserving all keys."
            )
            raw_final = call_openrouter_free(f"Elevate these lyrics and return clean JSON:\n{raw_draft}", polish_system, api_key) or raw_draft
            clean_final = re.sub(r"<think>[\s\S]*?</think>", "", raw_final).strip()
            clean_draft = re.sub(r"<think>[\s\S]*?</think>", "", raw_draft).strip()
            match = re.search(r"\{[\s\S]*\}", clean_final) or re.search(r"\{[\s\S]*\}", clean_draft)
            if match:
                try:
                    parsed = json.loads(match.group(0), strict=False)
                    if parsed.get("title") and parsed.get("lyrics"):
                        parsed.setdefault("bpm", bpm)
                        parsed.setdefault("key", key)
                        parsed["sonicDirection"] = chosen_direction
                        parsed["styleTags"] = f"{band['style_tags_base']}, {chosen_direction}, {parsed.get('styleTags', '')}".strip(", ")
                        parsed.setdefault("journalReflection", f"Explored {chosen_direction} at {bpm} BPM.")
                        parsed.setdefault("nextGoal", "Push into an even bolder rhythmic pocket next session.")
                        parsed.setdefault("banter", [])
                        return parsed
                except Exception as exc:
                    print(f"[SongSession] JSON parse error: {exc}", file=sys.stderr, flush=True)

    # Rotating high-craft fallback songs (only used if OPENROUTER_API_KEY is missing/down)
    reggae_fallbacks = [
        (
            "RIVER DON'T HURRY",
            "[Intro - deep one-drop rimshot and warm organ bubble]\n\n"
            "[Verse 1 - warm soulful roots vocal]\n"
            "Tell the anxious man to look at the stream\n"
            "Never runs in panic, still reaches the sea\n"
            "Every heavy burden has a time to fall\n"
            "Stand in your truth and you will stand tall\n\n"
            "[Chorus - rich roots vocal harmonies]\n"
            "River don't hurry, still finds the ocean\n"
            "Keep your heart steady in the commotion\n"
            "One love burning, quiet and strong\n"
            "Right where you stand is where you belong\n\n"
            "[Instrumental Break - deep sub-bass drop and dub guitar skank]\n\n"
            "[Verse 2]\n"
            "Babylon shouting, selling you fear\n"
            "Close your eyes a second, listen right here\n"
            "Roots go deeper when the wind blows hard\n"
            "Peace is a seed in your own backyard\n\n"
            "[Chorus]\n"
            "River don't hurry, still finds the ocean\n"
            "Keep your heart steady in the commotion\n\n"
            "[Outro - fading dub echo and spring reverb]",
        ),
        (
            "SUNRISE ON THE HILL",
            "[Intro - militant steppers drum beat and crisp skank guitar]\n\n"
            "[Verse 1 - soulful roots lead]\n"
            "Darkest hour always breaks into gold\n"
            "Truth is the story that never grows old\n"
            "Lift up your brother when the road gets steep\n"
            "Promises made are the promises we keep\n\n"
            "[Chorus - call and response roots harmonies]\n"
            "Oh, sunrise coming over the hill\n"
            "Cannot break a righteous will\n"
            "Sing it together, let the spirit rise\n"
            "No more clouds across our eyes\n\n"
            "[Instrumental Break - dub tape echo and horn stabs]\n\n"
            "[Chorus]\n"
            "Oh, sunrise coming over the hill\n"
            "Cannot break a righteous will\n\n"
            "[Outro - fading sub-bass]",
        ),
    ]
    rock_fallbacks = [
        (
            "WEIGHT OF THE WATER",
            "[Intro - sparse brooding acoustic guitar into heavy Drop D distortion]\n\n"
            "[Verse 1 - stark gritty male vocal]\n"
            "Hold my breath until the room goes still\n"
            "Swallow down a bitter pill\n"
            "You talk like time is on our side\n"
            "I got nothing left to hide\n\n"
            "[Chorus - soaring dark minor harmonies]\n"
            "Pull me under, pull me down\n"
            "Heavy water, hollow sound\n"
            "If I sink, just let me stay\n"
            "Wash the rust right off my name\n\n"
            "[Instrumental Break - thunderous Bonham drum fill and weeping guitar solo]\n\n"
            "[Verse 2]\n"
            "Same old mirror, different year\n"
            "Funny how you disappear\n"
            "Say my name and watch it break\n"
            "Every promise was a fake\n\n"
            "[Chorus]\n"
            "Pull me under, pull me down\n"
            "Heavy water, hollow sound\n\n"
            "[Outro - slow feedback fade]",
        ),
        (
            "TEETH IN THE DIRT",
            "[Intro - elastic slap bass locking onto heavy swung kick drum]\n\n"
            "[Verse 1 - raw gravelly rock vocal]\n"
            "Smile real wide for the crooked crown\n"
            "Watch them build it just to tear it down\n"
            "Pay your rent in sweat and bone\n"
            "Call a rented cage a home\n\n"
            "[Chorus - explosive heavy harmonies]\n"
            "Bite the dust and spit it back\n"
            "Still standing on the rail track\n"
            "No forgiveness, no retreat\n"
            "Hear the thunder under my feet\n\n"
            "[Instrumental Break - wild slap bass and screaming pinch harmonics]\n\n"
            "[Chorus]\n"
            "Bite the dust and spit it back\n"
            "Still standing on the rail track\n\n"
            "[Outro - slamming floor tom]",
        ),
    ]
    pool = reggae_fallbacks if band["short_id"] == "zion_static" else rock_fallbacks
    title, lyrics = pool[session_num % len(pool)]
    return {
        "title": title,
        "bpm": bpm,
        "key": key,
        "sonicDirection": chosen_direction,
        "styleTags": f"{band['style_tags_base']}, {chosen_direction}, {bpm} bpm, {key}",
        "lyrics": lyrics,
        "journalReflection": f"Session #{session_num}: leaned into {chosen_direction} at {bpm} BPM ({key}).",
        "nextGoal": "Push into a contrasting tempo and vocal phrasing next session.",
        "banter": [
            {"who": band["members"][0]["archetype"], "text": f"Stripped away the filler on '{title}'—every line has to mean something."},
            {"who": band["members"][3]["archetype"], "text": f"New groove direction today: {chosen_direction}."},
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
            found = extract_audio_path(result.get(k))
            if found:
                return found
    if isinstance(result, (list, tuple)):
        for item in result:
            found = extract_audio_path(item)
            if found:
                return found
    return None


def render_audio_via_acestep(style_tags: str, lyrics: str, duration_sec: int = 75, seed: int = -1) -> pathlib.Path | None:
    hf_token = os.environ.get("HF_TOKEN", "").strip() or None
    try:
        print("[ACE-Step] Connecting to victor/ace-step-jam ...", flush=True)
        client = Client("victor/ace-step-jam", token=hf_token, httpx_kwargs={"timeout": 300})
        print(f"[ACE-Step] Generating {duration_sec}s track (seed={seed}) ...", flush=True)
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
            return pathlib.Path(audio_file)
    except Exception as exc:
        print(f"[ACE-Step] victor/ace-step-jam failed: {exc}", file=sys.stderr, flush=True)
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
    catalog = load_json(CATALOG_PATH, {"updatedAt": "", "tracks": []})
    journal = load_json(JOURNAL_PATH, {"updatedAt": "", "bands": {}})

    band = pick_band(catalog, os.environ.get("BAND_ID", "auto"))
    producer_note = os.environ.get("PRODUCER_NOTE", "").strip()

    print(f"[Studio] Starting evolving session for {band['name']} ...", flush=True)
    session = write_song_session(band, catalog, journal, producer_note)
    print(f"[Studio] Track written: {session['title']} | Direction: {session['sonicDirection']}", flush=True)

    seed = random.randint(10000, 99999999)
    raw_audio = render_audio_via_acestep(session["styleTags"], session["lyrics"], duration_sec=75, seed=seed)
    if not raw_audio:
        print("[Studio] Free HF ZeroGPU Space was busy or rate-limited. Exiting cleanly.", file=sys.stderr, flush=True)
        return 1

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M")
    slug = re.sub(r"[^a-z0-9]+", "_", f"{band['short_id']}_{session['title'].lower()}").strip("_")
    mp3_path = transcode_to_mp3(raw_audio, TRACKS_DIR / f"{stamp}_{slug}.mp3")

    entry = {
        "id": f"trk_{stamp}_{random.randint(100, 999)}",
        "bandId": band["id"],
        "bandName": band["name"],
        "genre": band["genre"],
        "title": session["title"],
        "bpm": session["bpm"],
        "key": session["key"],
        "sonicDirection": session["sonicDirection"],
        "styleTags": session["styleTags"],
        "lyrics": session["lyrics"],
        "banter": session["banter"],
        "producerNote": producer_note,
        "audioUrl": f"tracks/{mp3_path.name}",
        "createdAt": now_iso,
        "seed": seed,
        "durationSec": 75,
        "engine": "Free OpenRouter + HF ZeroGPU ACE-Step v1.5",
    }

    tracks = [entry] + catalog.get("tracks", [])
    for old in tracks[MAX_TRACKS:]:
        old_file = REPO_ROOT / old.get("audioUrl", "")
        if old_file.is_file():
            old_file.unlink(missing_ok=True)
    catalog["updatedAt"] = now_iso
    catalog["tracks"] = tracks[:MAX_TRACKS]
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

    # Update persistent Band Evolution Journal (band_journal.json)
    b_hist = journal.setdefault("bands", {}).setdefault(band["id"], [])
    b_hist.insert(0, {
        "session": len(b_hist) + 1,
        "date": now_iso,
        "title": session["title"],
        "bpm": session["bpm"],
        "key": session["key"],
        "sonicDirection": session["sonicDirection"],
        "reflection": session.get("journalReflection", ""),
        "nextGoal": session.get("nextGoal", ""),
        "producerNote": producer_note,
    })
    journal["bands"][band["id"]] = b_hist[:20]
    journal["updatedAt"] = now_iso
    JOURNAL_PATH.write_text(json.dumps(journal, indent=2), encoding="utf-8")

    print(f"[Studio] Published '{entry['title']}' + updated band_journal.json!", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
