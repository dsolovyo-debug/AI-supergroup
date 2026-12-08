#!/usr/bin/env python3
"""Autonomous AI Supergroup Studio Runner ($0/month stack) with Backend Band Journal.

- Maintains `band_journal.json` so every band remembers its past sessions, critiques
  its own previous takes, and pushes into genuinely new musical directions each session.
- Draws songwriting craft from real legends (proverbial roots clarity for Reggae,
  stark poetic minimalism for dark grunge, razor-sharp wit for avant-funk).
- Renders real 60-second studio MP3s with singing via free HF ZeroGPU `victor/ace-step-jam`.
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
    # Claude 2026-12-07: checked against https://openrouter.ai/api/v1/models; the ids Gemini's v14 added
    # (llama-3.3-70b, gemma-3-27b, mistral-small-3.1, qwen3-next :free) and baidu/ernie-5.5-flash-preview:free
    # are not listed there any more, so they would only waste retries.
    "openrouter/free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "google/gemma-4-26b-a4b-it:free",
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
    {
        "id": "band_terrapin_drift",
        "short_id": "terrapin_drift",
        "name": "TERRAPIN DRIFT",
        "genre": "Psychedelic Jam Rock & Cosmic Americana",
        "style_tags_base": "1977 Grateful Dead and Jerry Garcia Band style psychedelic jam rock, cosmic Americana, warm weathered soulful male vocals with rich three-part folk-rock harmonies, sparkling clean-to-overdriven melodic electric guitar with Mutron envelope-filter jam runs, wandering melodic contrapuntal bass, loose swinging jazz-rock live drums, warm vintage analog board mix",
        "sonic_directions": [
            "breezy sunlit Mixolydian road-trip groove with sparkling clean guitar interplay and soaring jam solo",
            "funky 1977 Mutron envelope-filter disco-dead jam with dancing basslines and joyous sing-along chorus",
            "warm late-night Americana campfire ballad with weeping pedal-steel style guitar bends and tender storytelling",
            "rolling country-rock train-beat shuffle with bright acoustic-electric rhythm and celebratory vocal harmonies",
            "hypnotic space-folk psychedelic jam that drifts from gentle verse into an ecstatic triumphant guitar peak",
        ],
        "lyric_craft": (
            "Channel Robert Hunter and Jerry Garcia (Grateful Dead): timeless American folk-myth storytelling, "
            "rivers, freight trains, card games, mountain passes, desert stars, gentle wisdom, and warm human humor. "
            "Write effortless, singable folk-rock meter where every line flows naturally off the tongue like an old "
            "favorite song you already know the words to."
        ),
        "bpm_range": (82, 118),
        "keys": ["A Mixolydian", "G Major", "E Mixolydian", "D Major"],
        "members": [
            {"slot": "Lead Vocals", "archetype": "Bob Weir Archetype"},
            {"slot": "Lead Guitar", "archetype": "Jerry Garcia Archetype"},
            {"slot": "Bass", "archetype": "Phil Lesh Archetype"},
            {"slot": "Drums", "archetype": "Bill Kreutzmann Archetype"},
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
    # Fair rotation: prioritize bands with 0 tracks, otherwise the band that has
    # gone the longest since its most recent track (never repeating the last band).
    tracks = catalog.get("tracks", [])
    latest_by_band: dict[str, str] = {}
    for t in tracks:
        bid = t.get("bandId")
        ts = t.get("createdAt") or ""
        if bid and (bid not in latest_by_band or ts > latest_by_band[bid]):
            latest_by_band[bid] = ts
    ranked = sorted(BANDS, key=lambda b: (latest_by_band.get(b["id"], ""), b["id"]))
    return ranked[0]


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
                    "max_tokens": 2400,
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


STORY_SEEDS = [
    "leaving a small town before dawn with nothing but a half-tank of gas and a clear head",
    "running into an old friend years later and realizing you both grew into different people",
    "a long rainy night shift where the quiet hum of the city feels oddly peaceful",
    "a card game in a backroom diner where everybody is bluffing about more than their hand",
    "driving across a mountain pass as the weather breaks into golden afternoon light",
    "forgiving someone who never apologized, just so you can finally sleep easy",
    "the last summer weekend before everything in the neighborhood changed forever",
    "finding an old handwritten letter tucked inside a secondhand guitar case",
    "watching a storm roll across the harbor from a creaky wooden pier",
    "dancing through hard times with stubborn joy and zero regrets",
    "waking up in a borrowed coat on a train headed somewhere you've never been",
    "a quiet Sunday morning where the music on the radio says everything you couldn't",
]


def write_song_session(
    band: dict[str, Any],
    catalog: dict[str, Any],
    journal: dict[str, Any],
    producer_note: str,
) -> dict[str, Any]:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY secret is empty. Refusing to generate canned duplicate tracks.")

    band_entries = journal.get("bands", {}).get(band["id"], [])
    all_existing_titles = {
        (t.get("title") or "").strip().upper()
        for t in catalog.get("tracks", [])
        if t.get("title")
    }
    band_tracks_count = sum(1 for t in catalog.get("tracks", []) if t.get("bandId") == band["id"])
    last_directions = [e.get("sonicDirection", "") for e in band_entries[:3]]

    fresh_dirs = [d for d in band["sonic_directions"] if d not in last_directions] or band["sonic_directions"]
    chosen_direction = random.choice(fresh_dirs)
    story_seed = random.choice(STORY_SEEDS)
    bpm = random.randint(*band["bpm_range"])
    key = random.choice(band["keys"])
    session_num = max(len(band_entries), band_tracks_count) + 1

    journal_summary = "\n".join(
        f"- Session #{e.get('session')}: '{e.get('title')}' ({e.get('sonicDirection')}) -> Next goal: {e.get('nextGoal')}"
        for e in band_entries[:4]
    ) or "Fresh studio session — craft a cohesive, natural, unforgettable track."

    system_prompt = (
        f"You are the songwriter and producer for '{band['name']}' ({band['genre']}).\n"
        f"VOICE & LYRIC CRAFT: {band['lyric_craft']}\n"
        "SONGWRITING & VOCAL FLOW RULES (CRITICAL FOR REAL SINGING):\n"
        "1. Natural human speech rhythm: write lines that actually feel effortless to sing (6 to 10 syllables per line, consistent cadence within each verse, clean end-rhymes or slant-rhymes).\n"
        "2. Real narrative flow: Verse 1 sets a vivid scene -> Chorus delivers a simple, emotional, repeatable hook (4 lines) -> Verse 2 advances the story -> Bridge shifts perspective -> Final Chorus brings it home.\n"
        "3. NO filler buzzwords, NO choppy word-salad, NO abstract nonsense. Every line must mean something.\n"
        f"4. STRICTLY BANNED CLICHÉS: {BANNED_CLICHES}.\n"
        "5. Output ONLY a valid raw JSON object (no markdown fences, no commentary) with exact keys:\n"
        '{"title":"UNIQUE 2-4 WORD TITLE","bpm":92,"key":"A Minor",'
        '"styleTags":"concise musical production tags",'
        '"lyrics":"[Intro]\n...\n\n[Verse 1]\n...\n\n[Chorus]\n...\n\n[Verse 2]\n...\n\n[Chorus]\n...\n\n[Outro]",'
        '"journalReflection":"2 sentences on what the band discovered musically today",'
        '"nextGoal":"1 concrete sonic idea for the next session",'
        '"banter":[{"who":"Member","text":"1 short in-character studio remark"}]}'
    )

    forbidden_list = ", ".join(sorted(all_existing_titles)) or "None"
    user_prompt = (
        f"Session #{session_num} for {band['name']}.\n"
        f"Musical direction: {chosen_direction}. Target ~{bpm} BPM in {key}.\n"
        f"Storytelling spark (interpret organically in {band['name']}'s voice): {story_seed}.\n"
        f"Producer note: {producer_note or 'Focus on melodic vocal flow, authentic groove, and lyrics with real heart.'}\n"
        f"NEVER reuse or copy any of these existing titles: {forbidden_list}.\n"
        f"Recent studio journal:\n{journal_summary}"
    )

    for attempt in range(2):
        raw = call_openrouter_free(user_prompt, system_prompt, api_key)
        if not raw:
            continue
        cleaned = re.sub(r"<think>[\s\S]*?</think>", "", raw).strip()
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned).strip()
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if not match:
            print(f"[SongSession] Attempt {attempt + 1}: No JSON object found in OpenRouter output.", file=sys.stderr, flush=True)
            continue
        try:
            parsed = json.loads(match.group(0), strict=False)
            title = (parsed.get("title") or "").strip().upper()
            lyrics = (parsed.get("lyrics") or "").strip()
            if not title or not lyrics:
                continue
            if title in all_existing_titles:
                print(f"[SongSession] Duplicate title '{title}' rejected; retrying for a fresh song.", file=sys.stderr, flush=True)
                user_prompt += f"\nIMPORTANT: Do NOT use the title '{title}' — invent a completely new song and title."
                continue
            parsed["title"] = title
            parsed.setdefault("bpm", bpm)
            parsed.setdefault("key", key)
            parsed["sonicDirection"] = chosen_direction
            parsed["styleTags"] = f"{band['style_tags_base']}, {chosen_direction}, {parsed.get('styleTags', '')}".strip(", ")
            parsed.setdefault("journalReflection", f"Explored {chosen_direction} at {bpm} BPM.")
            parsed.setdefault("nextGoal", "Push into fresh rhythmic and harmonic territory next session.")
            parsed.setdefault("banter", [])
            return parsed
        except Exception as exc:
            print(f"[SongSession] Attempt {attempt + 1} JSON parse error: {exc}", file=sys.stderr, flush=True)

    raise RuntimeError(
        "OpenRouter free models were temporarily rate-limited or returned invalid JSON. "
        "Exiting cleanly instead of creating a duplicate fallback song."
    )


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


def render_audio_via_acestep(style_tags: str, lyrics: str, duration_sec: int = 60, seed: int = -1) -> pathlib.Path | None:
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
    try:
        session = write_song_session(band, catalog, journal, producer_note)
    except RuntimeError as exc:
        print(f"[Studio] No new track this run: {exc}", file=sys.stderr, flush=True)
        return 1
    print(f"[Studio] Track written: {session['title']} | Direction: {session['sonicDirection']}", flush=True)

    seed = random.randint(10000, 99999999)
    raw_audio = render_audio_via_acestep(session["styleTags"], session["lyrics"], duration_sec=60, seed=seed)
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
        "durationSec": 60,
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
