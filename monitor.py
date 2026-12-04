#!/usr/bin/env python3
"""Manage Steam Headless using Steam presence and network inactivity."""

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


def network_bytes(container_id):
    bus = ("/usr/bin/busctl", "--address=unix:path=/run/dbus/system_bus_socket", "--json=short")
    service = "org.freedesktop.systemd1"
    unit = json.loads(output(
        *bus, "call", service, "/org/freedesktop/systemd1",
        f"{service}.Manager", "GetUnit", "s", f"docker-{container_id}.scope",
    ))["data"]
    properties = output(
        *bus, "get-property", service, unit[0], f"{service}.Scope",
        "IPIngressBytes", "IPEgressBytes",
    )
    ingress, egress = (json.loads(line)["data"] for line in properties.splitlines())
    if any(type(value) is not int or not 0 <= value < 2**64 - 1 for value in (ingress, egress)):
        raise ValueError("Network accounting unavailable")
    return ingress, egress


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
    parser.add_argument("--idle-seconds", type=int, required=True)
    parser.add_argument("--key-file", type=Path, default=os.getenv("STEAM_KEY_FILE"))
    args = parser.parse_args()
    if args.idle_seconds < 1:
        parser.error("--idle-seconds must be positive")
    if not re.fullmatch(r"[0-9]{17}", args.steam_id):
        parser.error("--steam-id must be a 17-digit SteamID64")

    last_presence = None
    last_sample = None
    idle_since = 0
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
            status, container_id, started = container_state(args.container)
            if presence == "offline" and status == "running":
                sample = (container_id, started, network_bytes(container_id))
                now = time.monotonic()
                if sample != last_sample:
                    idle_since = now
                elif now - idle_since >= args.idle_seconds:
                    set_container_state("pause", args.container)
                    sample = None
                last_sample = sample
            else:
                last_sample = None
                if presence == "online":
                    action = {"paused": "unpause", "exited": "start", "created": "start"}.get(status)
                    if action:
                        set_container_state(action, args.container)
        except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
            last_sample = None
            error = True
            if not last_error:
                print("Steam container state, network counters or action unavailable", flush=True)
        last_error = error
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
