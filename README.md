# Purpose Board

It answers whether a homelab is doing its job, not just whether it is up.

Each check shows pass, fail, or pending, how long since it last passed, how many times in a row it has failed, and a sentence that says why.

Author: Jason Richardson (teamrustyonmars-byte)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

## Screenshot

The sample board. The sample config uses documentation addresses from `192.0.2.0/24` only.

![Purpose Board](docs/screenshot-desktop.png)

Phone width: [docs/screenshot-phone.png](docs/screenshot-phone.png).

## What it checks

Set these in a YAML file:

| Check | Question |
| --- | --- |
| Backup folder | Is the newest file young enough? |
| Restic | Is the newest snapshot young enough? (Skipped with a clear line if `restic` is not installed.) |
| Disk | Is this mount under your full-percent? |
| Failed units | Are any systemd units failed, here or over SSH? |
| HTTP / HTTPS | Does the address return the status you expect, and optional text? |
| Ping | Does the machine answer? |
| TLS | How many days are left on the certificate? |
| Command | Did your command exit 0? |

Optional phone alerts use [ntfy](https://ntfy.sh). A message goes out when a check **starts** failing and when it **recovers**. A check that is still failing does not send again.

There is no telemetry. The app only talks to the addresses in your config, and to ntfy if you turn that on.

## Install

1. From this folder, run `./install.sh`. That creates `.venv`, installs the libraries, and copies `config.example.yaml` to `config.yaml` if you do not have one yet.
2. Edit `config.yaml`.
3. Run `.venv/bin/python -m purpose_board` and open `http://127.0.0.1:8080`.

On Debian or Ubuntu, if `python3 -m venv` fails, install `python3-venv`, or install [uv](https://docs.astral.sh/uv/) and run `./install.sh` again.

### Docker

1. `cp config.example.yaml config.yaml`
2. Edit `config.yaml`.
3. `docker compose up -d`

The image is `python:3.12-alpine` plus the runtime libraries. The continuous-integration workflow fails the build if the image is 150 MB or larger. Results stay in the `board-data` volume.

## Config

`config.example.yaml` uses documentation addresses from `192.0.2.0/24` (TEST-NET-1) and the names `nas` and `example.com`. Replace them with your own.

| Key | Meaning |
| --- | --- |
| `listen` | `host:port`. Use `127.0.0.1:8080` if only this computer should open the page. |
| `interval_seconds` | How often every check runs. |
| `ntfy.enabled` | `true` sends the two alerts above. `token` can stay empty on a public topic. |
| `checks` | The list. Each item needs `id`, `name`, and `type`. |

SSH checks use your key and `BatchMode`. The remote command is `systemctl --failed --no-legend`. Commands you list under `type: command` run as the user that started the app, with no shell.

A TLS check reads the expiry of the certificate the server presents. Point `ca_file` at a private CA if the certificate is not in the public trust store.

## FAQ

**Where is the data?**  
In `data/purpose-board.db`, or whatever `PURPOSE_BOARD_DB` is set to. Docker uses the `board-data` volume at `/data/purpose-board.db`.

**What is the repeat count?**  
How many times in a row this check has failed. The first failure is 1. The next failure is 2. A pass sets it back to 0.

**Why did I only get one alert?**  
Alerts fire on the change into fail, and on the change back to pass. They do not fire on every repeat.

**Does this phone home?**  
No. FastAPI pulls in an OpenTelemetry API library. This app does not install an exporter and does not turn that on.

**Can I run it without Docker?**  
Yes. `./install.sh` then `.venv/bin/python -m purpose_board`.

## Develop

```sh
./install.sh
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

If `pip` is missing inside `.venv` (a `uv` environment), use `uv pip install --python .venv/bin/python -r requirements-dev.txt`.

## Licence

MIT. See [LICENSE](LICENSE) and [THIRD-PARTY.md](THIRD-PARTY.md).
