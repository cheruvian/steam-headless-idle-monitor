#!/usr/bin/env python3
"""Manage Steam Headless using Steam presence and Remote Play session state."""

import argparse
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path


DOCKER = ("/usr/bin/docker", "--host", "unix:///run/docker.sock")
API = "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/"
STATES = {
    0: "offline", 1: "online", 2: "busy", 3: "away",
    4: "snooze", 5: "looking-to-trade", 6: "looking-to-play",
}
POLL_SECONDS = 10


def output(*command):
    return subprocess.check_output(command, text=True, timeout=10, stderr=subprocess.DEVNULL)


def container_state(container):
    status, container_id, started = output(
        *DOCKER, "inspect", "--format", "{{.State.Status}} {{.Id}} {{.State.StartedAt}}", container,
    ).split()
    if not re.fullmatch(r"[0-9a-f]{64}", container_id):
        raise ValueError("Unexpected container ID")
    return status, container_id, started


def stream_stopped(container_id):
    # Match lifecycle events in the current log. If rotation removes the
    # evidence, wait for a new stop event before pausing.
    stop = ">>> Stopped desktop stream"
    events = output(
        *DOCKER, "exec", container_id, "/bin/grep", "-aE",
        r"^\[[^]]+\]\[[^]]+\] (Streaming initialized and listening|Streaming started to |>>> Starting desktop stream|>>> Stopped desktop stream[[:space:]]*$)",
        "/home/default/.steam/steam/logs/streaming_log.txt",
    ).splitlines()
    return bool(events) and events[-1].rstrip().endswith("] " + stop)


def get_presence(steam_id, key_file):
    if key_file is not None:
        key = key_file.read_text().strip()
        if not re.fullmatch(r"[a-fA-F0-9]{32}", key):
            raise ValueError("Invalid key format")
        query = urllib.parse.urlencode({"key": key, "steamids": steam_id})
        # Valve accepts the key as a query parameter. Never log the URL or exceptions.
        with urllib.request.urlopen(API + "?" + query, timeout=10) as response:
            players = json.load(response)["response"]["players"]
        return next(STATES[player["personastate"]] for player in players
                    if player["steamid"] == steam_id)

    url = f"https://steamcommunity.com/profiles/{steam_id}/?xml=1"
    with urllib.request.urlopen(url, timeout=10) as response:
        profile = ET.parse(response).getroot()
    state = profile.findtext("onlineState")
    if profile.findtext("steamID64") != steam_id or state not in {
        "online", "offline", "in-game",
    }:
        raise ValueError("Unrecognized public presence")
    return state


def set_container_state(action, container):
    subprocess.run(
        (*DOCKER, action, container), check=True, timeout=40,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"Steam container action: {action}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("container", help="Name of the existing Docker container")
    parser.add_argument("--steam-id", required=True)
    parser.add_argument("--key-file", type=Path, default=os.getenv("STEAM_KEY_FILE"))
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{17}", args.steam_id):
        parser.error("--steam-id must be a 17-digit SteamID64")

    last_presence = None
    last_error = False
    while True:
        try:
            presence = get_presence(args.steam_id, args.key_file)
        except (OSError, ValueError, KeyError, TypeError, StopIteration, ET.ParseError):
            presence = "unknown"
        if presence != last_presence:
            print(f"Steam presence: {presence}", flush=True)
            last_presence = presence

        error = False
        try:
            status, container_id, _ = container_state(args.container)
            if presence == "offline" and status == "running" and stream_stopped(container_id):
                set_container_state("pause", container_id)
            elif presence == "online":
                action = {"paused": "unpause", "exited": "start", "created": "start"}.get(status)
                if action:
                    set_container_state(action, container_id)
        except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
            error = True
            if not last_error:
                print("Steam container state, stream state or action unavailable", flush=True)
        last_error = error
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
