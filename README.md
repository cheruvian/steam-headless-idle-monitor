# Steam Headless Idle Monitor

Start, pause, and resume an existing Steam Headless Docker container based on
Steam presence and that container's network activity.

| Steam presence | Container | Action |
| --- | --- | --- |
| Online | Stopped or paused | Start or unpause |
| Offline | Running and no IP traffic for the configured timeout | Pause |

Every other case leaves the container as it is. A failed presence or network
lookup clears the idle countdown.

## Run on Linux

You need Python 3, a rootful Docker daemon using the systemd cgroup driver, and
a host with systemd IP accounting support. Run the monitor on the Docker host
with an account that can manage the target container.

Enable network accounting on its systemd scope:

```sh
container=steam-headless
id=$(sudo docker inspect --format '{{.Id}}' "$container")
sudo systemctl set-property "docker-$id.scope" IPAccounting=yes
systemctl show "docker-$id.scope" -p IPIngressBytes -p IPEgressBytes
```

Wait for numeric counters. If Compose replaces the container, enable accounting
on the new scope.

Run the monitor, substituting the existing container name and the SteamID64 of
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
