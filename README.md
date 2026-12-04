# Steam Headless Idle Monitor

Start, pause, and resume an existing Steam Headless Docker container based on
Steam presence and that container's network activity.

| Steam presence | Container | Action |
| --- | --- | --- |
| Online | Stopped or paused | Start or unpause |
| Offline | Running and no IP traffic for the configured timeout | Pause |

Every other case leaves the container as it is. A failed presence or network
lookup clears the idle countdown.

## Host setup

Use a Linux host with a rootful Docker daemon using the systemd cgroup driver
and systemd IP accounting support.

Enable network accounting on its systemd scope:

```sh
container=steam-headless
id=$(sudo docker inspect --format '{{.Id}}' "$container")
sudo systemctl set-property "docker-$id.scope" IPAccounting=yes
systemctl show "docker-$id.scope" -p IPIngressBytes -p IPEgressBytes
```

Wait for numeric counters. If Compose replaces the container, enable accounting
on the new scope.

## Run with Docker Compose

Set the existing target container, SteamID64, and idle timeout in a local
`.env` file:

```dotenv
STEAM_CONTAINER=steam-headless
STEAM_ID=STEAM_ID64
STEAM_IDLE_SECONDS=30
```

Then run:

```sh
docker compose up -d --build
docker compose logs -f monitor
```

The monitor uses the host's Docker socket to manage the target container and
the host's system D-Bus socket to read the systemd counters. Docker socket
access grants host-level control. Run the image only on a host you administer.

To use the Steam Web API with Compose, mount the private key file read-only
into the monitor and set `STEAM_KEY_FILE` to its path inside the container.

## Run directly

With Python 3 installed and access to the host's Docker socket, run the
monitor, substituting the existing container name and the SteamID64 of
the profile to monitor:

```sh
python3 monitor.py steam-headless --steam-id STEAM_ID64 --idle-seconds 30
```

The two policy settings are the Steam profile and idle timeout. The monitor
polls every 10 seconds. All IP traffic attributed to the container counts,
including background traffic and loopback.

The monitor reads public Steam presence by default. For the Steam Web API,
provide the API key in a private file outside this repository and pass its
path using `--key-file` or `STEAM_KEY_FILE`. The Steam Headless client can use
Friends & Chat **Invisible** mode to avoid keeping the account Online by itself.

Pausing freezes the entire container. Unsaved game progress stays in memory
and can be lost if the host reboots. A running game with no IP traffic is
eligible to pause under the rules above.

## Test

```sh
python3 -m unittest discover -s tests
```
