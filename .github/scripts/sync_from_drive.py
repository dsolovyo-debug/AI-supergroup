#!/usr/bin/env python3
"""Pure-GitHub Google Drive -> Repo sync script for AI-supergroup.
Authenticates read-only using GDRIVE_SERVICE_ACCOUNT_JSON (Google Cloud Service Account).

Syncs BOTH:
1. Newest YYYY-MM-DD_ai_supergroup_studio_vX.html (or index.html) -> index.html
2. Newest YYYY-MM-DD_github_cut_new_track.py (or cut_new_track.py) -> .github/scripts/cut_new_track.py
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import re
import sys
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

FOLDER_ID = "1qrM9i9TFcCPfDTI4Ed4ktY7fE_NvYpbQ"

TARGETS = [
    {
        "label": "Studio Frontend HTML",
        "pattern": r"^(?:\d{4}-\d{2}-\d{2}_ai_supergroup_studio_v([\d.]+)\.html|index\.html)$",
        "dest_path": "index.html",
        "required": True,
    },
    {
        "label": "Autonomous Track Cutter Script",
        "pattern": r"^(?:\d{4}-\d{2}-\d{2}_github_cut_new_track(?:_v([\d.]+))?\.py|cut_new_track\.py)$",
        "dest_path": ".github/scripts/cut_new_track.py",
        "required": False,
    },
]


def get_drive_service():
    raw = os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raise RuntimeError("Missing GDRIVE_SERVICE_ACCOUNT_JSON secret in GitHub repository settings.")
    info = json.loads(raw)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def list_folder_files(service, folder_id: str) -> list[dict]:
    items = []
    page_token = None
    q = f"'{folder_id}' in parents and trashed = false and mimeType != 'application/vnd.google-apps.folder'"
    while True:
        resp = service.files().list(
            q=q,
            fields="nextPageToken, files(id, name, modifiedTime, mimeType)",
            pageSize=100,
            pageToken=page_token,
        ).execute()
        items.extend(resp.get("files", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return items


def version_sort_key(file_obj: dict, match: re.Match) -> tuple:
    ver_str = match.group(1) if match.lastindex else None
    ver_tuple = tuple(int(x) for x in ver_str.split(".") if x.isdigit()) if ver_str else (0,)
    return (ver_tuple, file_obj.get("modifiedTime", ""))


def safe_dest(repo_root: pathlib.Path, rel_path: str) -> pathlib.Path:
    target = (repo_root / rel_path).resolve()
    if repo_root not in target.parents and target != repo_root:
        raise ValueError(f"Unsafe destination path outside repo: {rel_path}")
    return target


def download_file(service, file_id: str, dest: pathlib.Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = service.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, req)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    dest.write_bytes(buf.getvalue())


def main() -> int:
    repo_root = pathlib.Path(".").resolve()
    service = get_drive_service()
    all_files = [
        f for f in list_folder_files(service, FOLDER_ID)
        if not f.get("mimeType", "").startswith("application/vnd.google-apps.")
    ]

    for spec in TARGETS:
        pat = re.compile(spec["pattern"], re.IGNORECASE)
        matched = []
        for f in all_files:
            m = pat.match(f.get("name", ""))
            if m:
                matched.append((version_sort_key(f, m), f))

        if not matched:
            if spec["required"]:
                raise RuntimeError(f"No matching Drive file found for {spec['label']}.")
            print(f"[Sync] Skipping optional {spec['label']} (none found in Drive).")
            continue

        matched.sort(key=lambda pair: pair[0], reverse=True)
        newest = matched[0][1]
        dest = safe_dest(repo_root, spec["dest_path"])
        print(f"[Sync] {spec['label']}: {newest['name']} -> {spec['dest_path']}", flush=True)
        download_file(service, newest["id"], dest)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
