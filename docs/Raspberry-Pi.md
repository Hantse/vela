# Install Vela on an existing Raspberry Pi

The kit installs the Rust API and the Blazor app on Raspberry Pi OS using systemd. It preserves the operating system, existing settings and scans. A fresh installation starts in simulation mode. Keep motor power disconnected during software tests.

Run `dpkg --print-architecture` on the Pi to choose the kit.

| Result | Download |
|---|---|
| `arm64` | [64-bit Raspberry Pi OS](https://github.com/Hantse/vela/releases/latest/download/scanner-pi-arm64.tar.gz) |
| `armhf` | [32-bit Raspberry Pi OS](https://github.com/Hantse/vela/releases/latest/download/scanner-pi-armhf.tar.gz) |

Use the PC node and Pi kit from [the same release](https://github.com/Hantse/vela/releases). Before updating, back up your scans, finish any capture, support the arm and set `SCANNER_REAL=0` in `/etc/scanner-pi.env`. Restart the service when the scanner is idle. Use the SSH procedure below for updates.

## First installation on the Pi

Run these commands in a terminal on the Pi with an account that has `sudo` access. They select the matching kit and verify its checksum before installation. If the file is already on your PC, use the SSH method instead.

```sh
(
  set -eu
  arch=$(dpkg --print-architecture)
  case "$arch" in arm64|armhf) ;; *) echo "Unsupported architecture" >&2; exit 1 ;; esac
  kit="scanner-pi-$arch.tar.gz"
  url=https://github.com/Hantse/vela/releases/latest/download
  cd "$(mktemp -d)"
  curl -fsSLO "$url/$kit"
  curl -fsSLO "$url/SHA256SUMS.txt"
  awk -v file="$kit" '$2 == file' SHA256SUMS.txt | sha256sum --check -
  tar -xzf "$kit"
  cd scanner-pi
  sudo sh install.sh
)
```

## Install or update over SSH

The PC needs Python 3.10 or later and the OpenSSH commands `ssh` and `scp`. The Pi needs Raspberry Pi OS, systemd, Python 3, SSH and an account with `sudo` access. Use kits from trusted releases or commits. The installer runs the kit’s script with administrator privileges.

1. Check the architecture with `ssh user@vela.local "dpkg --print-architecture"`. Download the matching kit into the repository’s `logiciel/` directory on the PC. Compare its hash with [SHA256SUMS.txt](https://github.com/Hantse/vela/releases/latest/download/SHA256SUMS.txt). In PowerShell, run `Get-FileHash logiciel/scanner-pi-arm64.tar.gz -Algorithm SHA256`.
2. Finish all scans, support the arm and disconnect motor power. If the Pi is running in hardware mode, set `SCANNER_REAL=0` in `/etc/scanner-pi.env` and run `sudo systemctl restart scanner-pi` while idle. Back up your captures and keep the previous kit in case you need to reinstall it.
3. Run the following commands from the repository root. The first checks the local archive. The second connects to the Pi, checks the architecture and transfer checksum, installs the kit and verifies the API.

    ```powershell
    python pi/deploy.py --check logiciel/scanner-pi-arm64.tar.gz
    python pi/deploy.py logiciel/scanner-pi-arm64.tar.gz user@vela.local
    ```

   For a 32-bit OS, change `arm64` to `armhf` in both filenames and append `--arch armhf` to both commands. You can substitute an OpenSSH host alias for `user@vela.local`. Use `python3` if your system has no `python` command.

Deployment refuses to stop an active scan or a service still running in hardware mode. It replaces the app in `/opt/scanner-pi` and the systemd unit, preserves `/etc/scanner-pi.env` and leaves scans in `/var/lib/scanner-pi`. If installation fails, check `sudo journalctl -u scanner-pi -n 60 --no-pager`. To roll back, deploy the previous kit.

## Open the interface

On the PC, replace `user` with your account name. On the first connection, check the Pi’s SSH host key fingerprint. Compare it with the output of `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the Pi.

    ssh -L 8787:127.0.0.1:8787 user@vela.local

In the resulting SSH session, check the service and API.

    systemctl is-active scanner-pi
    curl -fsS http://127.0.0.1:8787/api/status

The service should report `active`. Look for `"simulation":true` and `"state":"idle"` in the API response. Keep the tunnel open and visit [Vela](http://127.0.0.1:8787/) on the PC. If the local port is in use, replace the first `8787` with `8788` and open port 8788 in the browser. Run **Low** and check for 16 simulated positions.

The Rust API and Blazor app share one local address. For phone or remote access, install Tailscale separately on the Pi, sign in and follow the [Tailscale Serve and hardware setup instructions](../logiciel/LIRE-MOI.md). Keep Tailscale tokens, Wi-Fi passwords and private SSH keys out of the repository and release artifacts.

## Set up camera calibration

Follow the [calibration guide](Calibration.md) after testing the hardware and pairing a compatible PC node. Calibration requires a real camera and a fixed lens position. Edit `/etc/scanner-pi.env` and set `SCANNER_LENS_POSITION` to a value you have tested for sharpness. For example, `SCANNER_LENS_POSITION=4.0` requests 4 dioptres. Set `SCANNER_FULL_RES` to the resolution you will use for scanning, then restart the service while idle.

The Pi uses the same focus setting for the checkerboard and scans. Changing the focus or resolution makes the stored profile incompatible. Start a new calibration series after either change. Existing scans keep their own profiles. Without `SCANNER_LENS_POSITION`, scans use the camera’s default focus mode and guided calibration stays unavailable.

## Build from source

The [software guide](../logiciel/LIRE-MOI.md#build-the-pi-kit-on-linux) lists the dependencies and cross-compilation steps for both kits. Use the same installation instructions after building.
