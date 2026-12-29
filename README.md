<p align="center">
  <img src="docs/banner.png" alt="VALO-READOUT" width="100%">
</p>

<p align="center">
  <a href="https://github.com/DevHachiman/valo-readout/releases/latest"><img src="https://img.shields.io/badge/DOWNLOAD-f5a63c?style=for-the-badge" alt="Download"></a>
  <a href="https://github.com/DevHachiman/valo-readout/releases/latest"><img src="https://img.shields.io/github/v/release/DevHachiman/valo-readout?style=for-the-badge&label=VERSION&labelColor=131920&color=243040" alt="Version"></a>
  <img src="https://img.shields.io/badge/WINDOWS-243040?style=for-the-badge" alt="Windows">
  <a href="LICENSE"><img src="https://img.shields.io/badge/MIT-243040?style=for-the-badge" alt="MIT license"></a>
</p>

<p align="center">
  <b>The rank and stats of your whole lobby, live. Your ranked history, saved on your PC.</b><br>
  No account, no overlay, nothing to install.
</p>

<p align="center">
  <img src="docs/demo.gif" alt="VALO-READOUT showing live parties, ranked encounters, player stats and match history" width="100%">
</p>

<p align="center">
  <img src="docs/discord.png" alt="Discord status with map, score, agent, party and rank" width="440">
</p>

<p align="center">
  <b>Discord status included.</b> Your match, live on your profile.
</p>

## Quick start

1. Download `valo-readout.exe` from [Releases](https://github.com/DevHachiman/valo-readout/releases/latest).
2. Start Valorant.
3. Run the exe. The tracker opens in your browser.

If Windows shows *"Windows protected your PC"*, click **More info → Run anyway**. To quit, use the power button: closing the tab leaves the tracker running.

> [!IMPORTANT]
> **Open the tracker at least every 40 ranked matches.** Riot only keeps your recent ones, and what it drops before the tracker reads it is gone for good.

## Features

<table>
  <tr><td><b>Full lobby</b></td><td>Agent, level, rank, last act, peak, ranked games, k/d, ACS, HS and win rate of every player</td></tr>
  <tr><td><b>Your side</b></td><td>Attack or defense, already in agent select</td></tr>
  <tr><td><b>Match server</b></td><td>Frankfurt, Paris, London...</td></tr>
  <tr><td><b>Players you met</b></td><td>Open the encounter count to see past ranked games, maps, agents and results</td></tr>
  <tr><td><b>Party</b></td><td>Your party in the lobby and in game, marked with a shared color</td></tr>
  <tr><td><b>Discord status</b></td><td>Map, score, agent, party and rank on your Discord profile, with a button to turn it off</td></tr>
  <tr><td><b>Rank card</b></td><td>Rank, RR, peak, act stats, top agent, best map</td></tr>
  <tr><td><b>History, maps, acts</b></td><td>Last 10 matches with RR, stats per map, every act you played</td></tr>
  <tr><td><b>Local archive</b></td><td>Every match it reads stays on your PC, even after Riot drops it</td></tr>
</table>

## API key (optional)

A free HenrikDev key extends stats to almost the whole act, yours and the lobby's, and loads the lobby in seconds instead of minutes.

1. Log in to the [dashboard](https://api.henrikdev.xyz/dashboard/) with Discord.
2. Open **API Keys → Generate New Key**.
3. Name: `valo-readout`. Tier: **Standard**. Leave **Commercial** unchecked.
4. Copy the **Access Token**, click the key button in the tracker and paste it.

## Your data

Riot only exposes your recent ranked matches, usually 40 to 80. The tracker saves every match it reads to `%LOCALAPPDATA%\valo-readout\matches.json`, so your history grows past that limit. Back up that file: it can't be downloaded again.

The tracker only connects to Riot, HenrikDev, valorant-api.com and GitHub. No ads, no telemetry.

## FAQ

<details>
<summary><b>Can I get banned?</b></summary>

The tracker only reads data, through the same endpoints other trackers use. It doesn't touch the game's memory or files and doesn't automate anything. These endpoints aren't a public API though, so Riot gives no guarantees.

</details>

<details>
<summary><b>My antivirus flags the exe</b></summary>

Exes built with PyInstaller often trigger false positives. The source is here: read `bridge.py`, or build your own exe with `costruisci.bat`.

</details>

<details>
<summary><b>Does it lower my FPS?</b></summary>

No. It's a separate program with no overlay.

</details>

<details>
<summary><b>Can it show who is queued together in a match?</b></summary>

A cyan border marks your party in game. **DUO?** and **TRIO?** mark players who queued together in a previous match. Each group gets its own color. In ranked, when your party has five players, the opposing team shares one color too.

</details>

<details>
<summary><b>Run from source</b></summary>

Requires Python 3.11 or newer.

```bash
git clone https://github.com/DevHachiman/valo-readout
cd valo-readout
pip install -r requirements.txt
python bridge.py
```

| Flag | What it does |
|---|---|
| `--port 7890` | Changes the port |
| `--mock` | Sample data, no game needed |
| `--no-browser` | Doesn't open the browser |
| `--diag` | Tests every endpoint and prints the result |
| `--peek 0` | Doesn't read other players' match history |

</details>

## License

MIT, see [LICENSE](LICENSE). Copyright © 2026 [DevHachiman](https://github.com/DevHachiman).

VALORANT and Riot Games are trademarks or registered trademarks of Riot Games, Inc. This project is not affiliated with, endorsed by, or sponsored by Riot Games, and uses unofficial, read-only endpoints of the Riot client.
