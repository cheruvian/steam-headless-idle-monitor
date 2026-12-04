# Steam Headless Idle Monitor

Start, pause, and resume an existing Steam Headless Docker container based on
Steam presence and the container's Steam Remote Play log.

| Steam presence | Container | Action |
| --- | --- | --- |
| Online | Stopped or paused | Start or unpause |
| Offline | Running and latest stream lifecycle event is `Stopped desktop stream` | Pause |

Every other case leaves the container as it is. The monitor reads Steam's
current Remote Play log at `/home/default/.steam/steam/logs/streaming_log.txt`
inside the target container. It waits for a matching stop event when the log is
unavailable or has no recognizable stream lifecycle events.

## Run with Docker Compose

Set the existing target container and SteamID64 in a local
`.env` file:

```dotenv
STEAM_CONTAINER=steam-headless
STEAM_ID=STEAM_ID64
```

Then run:

```sh
docker compose up -d --build
docker compose logs -f monitor
```

The monitor uses the Docker socket to read the target container's log and manage
its lifecycle. Docker socket access grants host-level control.

To use the Steam Web API with Compose, mount the private key file read-only
into the monitor and set `STEAM_KEY_FILE` to its path inside the container.

## Run directly

With Python 3 installed and access to the host's Docker socket, run the
monitor, substituting the existing container name and the SteamID64 of
the profile to monitor:

```sh
python3 monitor.py steam-headless --steam-id STEAM_ID64
```

The monitor polls every 10 seconds.

The monitor reads public Steam presence by default. For the Steam Web API,
provide the API key in a private file outside this repository and pass its
path using `--key-file` or `STEAM_KEY_FILE`. The Steam Headless client can use
Friends & Chat **Invisible** mode to avoid keeping the account Online by itself.

Pausing freezes the entire container. Unsaved game progress stays in memory
and can be lost if the host reboots. A game left running after a stream ends is eligible to pause.

## Test

```sh
python3 -m unittest discover -s tests
```
