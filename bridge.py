from __future__ import annotations

import argparse
import asyncio
import base64
import collections
import contextlib
import datetime
import hashlib
import json
import logging
import os
import random
import re
import ssl
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import aiohttp
    from aiohttp import web
except ImportError:
    sys.exit("Manca aiohttp. Installa con:  pip install -r requirements.txt")

LOG = logging.getLogger("valo")

LOG_LINES: "collections.deque[dict[str, Any]]" = collections.deque(maxlen=300)


MESSAGES = {
    "Collegato come %s#%s  region=%s shard=%s build=%s":
        "Connected as %s#%s  region=%s shard=%s build=%s",
    "Incontri salvati: %d partite, %d giocatori":
        "Saved encounters: %d matches, %d players",
    "Tolte %d lobby non ranked dagli incontri":
        "Removed %d non-ranked lobbies from encounters",
    "Icone dei rank scaricate: %d":
        "Rank icons downloaded: %d",
    "Tolte %d lobby mai finite (dodge o remake)":
        "Removed %d unfinished lobbies (dodge or remake)",
    "Cache partite: %d":
        "Match cache: %d",
    "matches.json non letto (%s)":
        "Can't read matches.json (%s)",
    "matches.json non salvato (%s)":
        "Can't save matches.json (%s)",
    "matches.json corrotto, spostato in %s":
        "matches.json corrupt, moved to %s",
    "matches.json ripristinato dal backup":
        "matches.json restored from backup",
    "matches.json ha %d partite, il backup %d. Backup non aggiornato.":
        "matches.json has %d matches, the backup %d. Backup not updated.",
    "Cache lobby: %d partite":
        "Lobby cache: %d matches",
    "Cronologia competitive non leggibile: %s":
        "Can't read competitive history: %s",
    "Match %s non leggibile: %s":
        "Can't read match %s: %s",
    "Act in corso: %d da Riot, %d da HenrikDev, medie su %d "
    "(Riot ne riporta %d)":
        "Current act: %d from Riot, %d from HenrikDev, averages over %d "
        "(Riot reports %d)",
    "Cambio account: %s#%s":
        "Account switched: %s#%s",
    "Aggiorno statistiche":
        "Refreshing stats",
    "Aggiorno statistiche (%s)":
        "Refreshing stats (%s)",
    "Aggiornamento statistiche fallito: %s":
        "Stats refresh failed: %s",
    "Rate limit Riot (429), riprovo tra %.0fs (%d/3)":
        "Riot rate limit (429), retrying in %.0fs (%d/3)",
    "sessionLoopState assente dalla presenza, uso core-game e pregame.":
        "sessionLoopState missing from presence, using core-game and pregame.",
    "Stato partita: %s -> %s":
        "Match state: %s -> %s",
    "Stato partita: %s -> %s (da core-game/pregame)":
        "Match state: %s -> %s (from core-game/pregame)",
    "Partita nuova: %s":
        "New match: %s",
    "Lobby ferma su %s con stato %s, rileggo token e identità.":
        "Lobby stuck on %s with state %s, reloading token and identity.",
    "Partita cambiata (%s -> %s), lobby azzerata":
        "Match changed (%s -> %s), lobby cleared",
    "Roster partita %s (%s): %d in squadra, %d avversari":
        "Match roster %s (%s): %d allies, %d enemies",
    "Party di %d: %s":
        "Party of %d: %s",
    "Medie: %d/%d giocatori in %.0fs, %d partite, %d in cache, %d 429 da Riot":
        "Averages: %d/%d players in %.0fs, %d matches, %d cached, %d Riot 429s",
    "Websocket: variante '%s' accettata":
        "Websocket: variant '%s' accepted",
    "%s In attesa.":
        "%s Waiting.",
    "%s (%s). In attesa.":
        "%s (%s). Waiting.",
    "Riot Client attivo, Valorant assente dalla presenza.":
        "Riot Client up, Valorant not in presence.",
    "API locale non raggiungibile":
        "Local API unreachable",
    "Presenza Valorant trovata.":
        "Valorant presence found.",
    "Websocket presenze attivo":
        "Presence websocket up",
    "Websocket chiuso (%s), riprovo in background.":
        "Websocket closed (%s), retrying in background.",
    "Websocket rifiutato dal client (build %s), uso polling ogni 2s.":
        "Websocket rejected by the client (build %s), polling every 2s.",
    "Dashboard collegato (%d attivi)":
        "Dashboard connected (%d active)",
    "Dashboard scollegato (%d attivi)":
        "Dashboard disconnected (%d active)",
    "Chiusura richiesta dal dashboard.":
        "Shutdown requested from the dashboard.",
    "Richiesta a %s bloccata, origine %s":
        "Request to %s blocked, origin %s",
    "Richiesta bloccata, host %s":
        "Request blocked, host %s",
    "Discord collegato, stato attivo.":
        "Discord connected, status active.",
    "Chiave HenrikDev salvata.":
        "HenrikDev key saved.",
    "Chiave HenrikDev salvata. Account non ancora su HenrikDev.":
        "HenrikDev key saved. Account not on HenrikDev yet.",
    "Regione '%s' dal client non valida per Valorant, serve ShooterGame.log.":
        "Client reports region '%s', not valid for Valorant. ShooterGame.log "
        "is needed.",
    "Regione corretta: %s/%s invece di %s/%s":
        "Region corrected: %s/%s instead of %s/%s",
    "Versione %s disponibile (installata: %s)":
        "Version %s available (installed: %s)",
    "Update fallito: %s":
        "Update failed: %s",
    "Aggiornato alla versione %s, riavvio.":
        "Updated to version %s, restarting.",
    "avvio": "startup",
    "richiesta manuale": "manual request",
    "dal dashboard": "from the dashboard",
    "riprovo dopo un errore": "retry after an error",
    "fine partita": "match end",
    "cambio account": "account switch",
    "chiave nuova": "new key",
    "periodico": "periodic",
    "nuova": "new",
    "vuota": "empty",
    "Riot Client non avviato (lockfile assente).":
        "Riot Client not running (no lockfile).",
    "Regione non rilevata. Entra nel menu di Valorant o imposta VALO_REGION "
    "e VALO_SHARD.":
        "Region not detected. Open the Valorant menu or set VALO_REGION and "
        "VALO_SHARD.",
    "Versione client non rilevata.":
        "Client version not detected.",
    "Valorant non è avviato.":
        "Valorant is not running.",
}


def tr_en(text: str) -> str:
    return MESSAGES.get(text, text)


class UILogHandler(logging.Handler):

    def emit(self, record: logging.LogRecord) -> None:
        with contextlib.suppress(Exception):
            LOG_LINES.append({
                "at": record.created,
                "level": record.levelname,
                "text": record.getMessage(),
                "en": self.in_english(record),
            })

    @staticmethod
    def in_english(record: logging.LogRecord) -> str:
        args = record.args if isinstance(record.args, tuple) else (
            () if record.args is None else (record.args,))
        try:
            english = tr_en(str(record.msg))
            return english % tuple(
                tr_en(a) if isinstance(a, str) else getattr(a, "en", a) for a in args
            ) if args else english
        except Exception:
            return record.getMessage()

HERE = Path(__file__).resolve().parent
WEB_DIR = HERE / "web"

UI_VERSION = "77"
APP_VERSION = "2.3"

RELEASE_API = ("https://api.github.com/repos/DevHachiman/valo-readout/releases/latest")
RELEASE_PAGE = "https://github.com/DevHachiman/valo-readout/releases/latest"
NOME_EXE = "valo-readout.exe"
REPO_PAGE = "https://github.com/DevHachiman/valo-readout"
DISCORD_APP = "1587543929975480323"
DISCORD_OGNI = 20
DISCORD_PIPE = r"\\.\pipe\discord-ipc-{}"
RANK_ART = ("https://media.valorant-api.com/competitivetiers/"
            "03621f52-342b-cf4e-4f86-9350a49c6d04/{}/largeicon.png")
CONTROLLO_OGNI = 6 * 3600
SCARICO_MAX = 200 * 1024 * 1024
CODA_INCONTRI = "competitive"
DETTAGLI_INCONTRI = 8
PARTY_HISTORY_MAX = 128
HOST_AMMESSI = ("github.com", "objects.githubusercontent.com",
                "release-assets.githubusercontent.com")


def da_github(url: str) -> bool:
    with contextlib.suppress(Exception):
        pezzi = urllib.parse.urlsplit(url)
        return pezzi.scheme == "https" and pezzi.hostname in HOST_AMMESSI
    return False


def versione_numeri(testo: str) -> tuple[int, ...]:
    pezzi = re.findall(r"\d+", str(testo or ""))
    return tuple(int(x) for x in pezzi[:4]) if pezzi else (0,)


def piu_recente(remota: str, locale: str = "") -> bool:
    return versione_numeri(remota) > versione_numeri(locale or APP_VERSION)


def exe_corrente() -> "Path | None":
    if not getattr(sys, "frozen", False):
        return None
    with contextlib.suppress(Exception):
        return Path(sys.executable).resolve()
    return None


def file_vecchio(exe: "Path") -> "Path":
    return exe.with_name(exe.stem + ".vecchio")


def butta_il_vecchio(exe: "Path | None", tentativi: int = 1) -> None:
    if exe is None:
        return
    avanzo = file_vecchio(exe)
    for _ in range(max(1, tentativi)):
        if not avanzo.exists():
            return
        try:
            avanzo.unlink()
            return
        except OSError:
            time.sleep(0.5)


def ambiente_pulito() -> dict[str, str]:
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("_MEI", "_PYI"))}


def pulisci_in_sottofondo() -> None:
    exe = exe_corrente()
    if exe is None or not file_vecchio(exe).exists():
        return
    threading.Thread(target=butta_il_vecchio, args=(exe, 20),
                     daemon=True).start()


def find_index() -> "Path | None":
    for cand in (WEB_DIR / "index.html", HERE / "index.html"):
        if cand.is_file():
            return cand
    return None


def index_ui_version() -> str | None:
    page = find_index()
    if page is None:
        return None
    try:
        text = page.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    m = re.search(r'name="valo-ui"\s+content="([^"]+)"', text)
    return m.group(1) if m else "assente"


MISSING_PAGE = """<!DOCTYPE html><html lang="it"><meta charset="utf-8">
<title>index.html mancante</title>
<style>body{{background:#10171a;color:#e8e4da;font:14px/1.7 ui-monospace,monospace;
padding:56px 32px;max-width:660px}}b{{color:#f0a23c}}code{{color:#f0a23c}}
p{{color:#7d8f94}}</style>
<p><b>Manca index.html.</b></p>
<p>bridge.py non trova index.html. Deve stare in uno di questi percorsi:</p>
<p><code>{a}</code><br><code>{b}</code></p>
<p>Poi ricarica la pagina.</p>
</html>"""


TIERS = [
    "Unranked", "-", "-",
    "Iron 1", "Iron 2", "Iron 3",
    "Bronze 1", "Bronze 2", "Bronze 3",
    "Silver 1", "Silver 2", "Silver 3",
    "Gold 1", "Gold 2", "Gold 3",
    "Platinum 1", "Platinum 2", "Platinum 3",
    "Diamond 1", "Diamond 2", "Diamond 3",
    "Ascendant 1", "Ascendant 2", "Ascendant 3",
    "Immortal 1", "Immortal 2", "Immortal 3",
    "Radiant",
]

SHARD_BY_REGION = {
    "na": "na", "latam": "na", "br": "na",
    "eu": "eu", "ap": "ap", "kr": "kr", "pbe": "pbe",
}

REGION_ALIAS = {
    "euw": "eu", "euw1": "eu", "eune": "eu", "eun1": "eu", "eu1": "eu",
    "tr": "eu", "tr1": "eu", "ru": "eu", "ru1": "eu", "me": "eu", "me1": "eu",
    "oce": "ap", "oc1": "ap", "sg": "ap", "sg2": "ap", "tw": "ap", "tw2": "ap",
    "vn": "ap", "vn2": "ap", "th": "ap", "th2": "ap", "ph": "ap", "ph2": "ap",
    "id": "ap", "jp": "ap", "jp1": "ap", "sea": "ap",
    "lan": "latam", "la1": "latam", "las": "latam", "la2": "latam",
    "na1": "na", "br1": "br", "kr1": "kr",
}


def normalize_region(region: str) -> tuple[str, str]:
    region = REGION_ALIAS.get(region, region)
    return region, SHARD_BY_REGION.get(region, "")

CLIENT_PLATFORM = (
    "ew0KCSJwbGF0Zm9ybVR5cGUiOiAiUEMiLA0KCSJwbGF0Zm9ybU9TIjogIldpbmRvd3MiLA0K"
    "CSJwbGF0Zm9ybU9TVmVyc2lvbiI6ICIxMC4wLjE5MDQyLjEuMjU2LjY0Yml0IiwNCgkicGxh"
    "dGZvcm1DaGlwc2V0IjogIlVua25vd24iDQp9"
)

QUEUE_LABELS = {
    "competitive": "Competitive",
    "unrated": "Unrated",
    "swiftplay": "Swiftplay",
    "spikerush": "Spike Rush",
    "deathmatch": "Deathmatch",
    "ggteam": "Escalation",
    "hurm": "Team Deathmatch",
    "premier": "Premier",
    "fortcollins": "Retake",
    "onefa": "Replication",
    "dodgeball": "Knockout",
    "valaram": "All Random One Site",
    "snowball": "Snowball Fight",
    "newmap": "Summit",
    "skirmish2v2": "Skirmish: 2v2",
    "skirmishascension1v1": "Skirmish: Ascension 1v1",
    "skirmishascension2v2": "Skirmish: Ascension 2v2",
    "custom": "Custom Game",
    "": "Custom",
}

CACHE_VERSION = 1
ROW_CACHE_VERSION = 3

FFA_QUEUES = {"deathmatch"}

ROUNDS_PER_HALF = {
    "competitive": 12, "unrated": 12, "premier": 12, "": 12,
    "swiftplay": 4, "spikerush": 3, "onefa": 4,
}

STATE_LABELS = {
    "MENUS": "Nei menu",
    "PREGAME": "Agent select",
    "INGAME": "In partita",
    "AWAY": "Assente",
    "OFFLINE": "Offline",
}


def local_appdata() -> Path:
    p = os.environ.get("LOCALAPPDATA")
    if p:
        return Path(p)
    return Path.home() / "AppData" / "Local"


LOCKFILE_PATH = Path(
    os.environ.get("VALO_LOCKFILE")
    or local_appdata() / "Riot Games" / "Riot Client" / "Config" / "lockfile"
)
SHOOTER_LOG = local_appdata() / "VALORANT" / "Saved" / "Logs" / "ShooterGame.log"
CACHE_FILE = local_appdata() / "valo-readout" / "matches.json"
BACKUP_FILE = local_appdata() / "valo-readout" / "matches.backup.json"
BACKUP_OGNI = 86400
STARTUP_LOG = local_appdata() / "valo-readout" / "bridge.log"
PEEK_CACHE_FILE = local_appdata() / "valo-readout" / "peeked.json"
INSTANCE_LOCK = local_appdata() / "valo-readout" / "bridge.lock"
PEEK_CACHE_MAX = 12000
INCONTRI_MAX = 4000
INCONTRI_ATTESA = 7 * 86400
TIER_DIR = local_appdata() / "valo-readout" / "tiers"
DISCORD_OFF = local_appdata() / "valo-readout" / "discord.off"
PEEK_ACT = -1


def attesa_429(exc: aiohttp.ClientResponseError, tentativo: int) -> float:
    pausa = 2.0 * tentativo
    with contextlib.suppress(Exception):
        pausa = float((exc.headers or {}).get("Retry-After") or pausa)
    return min(max(pausa, 1.0), 30.0)


def short_error(exc: BaseException) -> str:
    if isinstance(exc, aiohttp.ClientConnectorError):
        return f"{exc.host}:{exc.port} {type(exc.os_error).__name__}"
    text = str(exc)
    return re.sub(r"\s*ssl:<[^>]*>", "", text).strip() or type(exc).__name__


def side_label(team: str, rounds_played: int | None,
               queue: str = "competitive") -> str:
    if not team:
        return ""
    parte = "attacco" if str(team).lower() == "red" else "difesa"
    meta = ROUNDS_PER_HALF.get(str(queue).lower())
    if meta is None:
        return ""
    if rounds_played is None:
        return parte
    if meta == 12 and rounds_played >= 24:
        return ""
    if rounds_played >= meta:
        parte = "difesa" if parte == "attacco" else "attacco"
    return parte


def server_label(pod: str) -> str:
    m = re.search(r"-gp-([a-z-]+?)(?:-awsedge)?-\d+$", str(pod).lower())
    return m.group(1).replace("-", " ").title() if m else ""


def iso_ms(value: Any) -> int:
    with contextlib.suppress(Exception):
        testo = str(value).replace("Z", "+00:00")
        return int(datetime.datetime.fromisoformat(testo).timestamp() * 1000)
    return 0


def arte_valida(url: Any) -> bool:
    return bool(re.fullmatch(r"https://[\w./-]+", str(url or "")))


def scrivi_intero(percorso: Path, testo: str) -> None:
    provvisorio = percorso.with_name(percorso.name + ".tmp")
    with open(provvisorio, "w", encoding="utf-8") as f:
        f.write(testo)
        f.flush()
        os.fsync(f.fileno())
    os.replace(provvisorio, percorso)


def remote_ssl() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    with contextlib.suppress(Exception):
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
    return ctx


class BridgeError(RuntimeError):

    def __init__(self, message: str, en: str = "") -> None:
        super().__init__(message)
        self.en = en or tr_en(message)


HENRIK_KEY_FILE = local_appdata() / "valo-readout" / "henrik.key"
HENRIK_BASE = "https://api.henrikdev.xyz/valorant"


class Henrik:

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self.session = session
        self.key = os.environ.get("VALO_HENRIK_KEY", "").strip()
        if not self.key:
            with contextlib.suppress(OSError):
                self.key = HENRIK_KEY_FILE.read_text(encoding="utf-8").strip()
        self._calls: list[float] = []
        self._lock = asyncio.Lock()
        self.vivo: bool | None = None
        self._ko = 0

    @property
    def enabled(self) -> bool:
        return bool(self.key)

    def _risposta(self, ok: bool) -> None:
        self._ko = 0 if ok else self._ko + 1
        if ok or self._ko >= 2:
            self.vivo = ok

    async def adopt(self, key: str, region: str, puuid: str) -> str:
        key = key.strip()
        if not key:
            return "vuota"
        url = f"{HENRIK_BASE}/v1/by-puuid/lifetime/matches/{region}/{puuid}"
        try:
            async with self.session.get(
                url, headers={"Authorization": key},
                params={"mode": "competitive", "size": "1"},
            ) as r:
                esito = ""
                if r.status == 404:
                    esito = "nuovo"
                elif r.status != 200:
                    return f"http {r.status}"
        except Exception as exc:
            return short_error(exc)

        with contextlib.suppress(OSError):
            HENRIK_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            HENRIK_KEY_FILE.write_text(key, encoding="utf-8")
        self.key = key
        if esito == "nuovo":
            LOG.info("Chiave HenrikDev salvata. Account non ancora su HenrikDev.")
        else:
            LOG.info("Chiave HenrikDev salvata.")
        return esito

    async def _throttle(self) -> None:
        async with self._lock:
            now = time.time()
            self._calls = [t for t in self._calls if now - t < 60]
            if len(self._calls) >= 26:
                await asyncio.sleep(max(0.0, 60 - (now - self._calls[0]) + 0.5))
                now = time.time()
                self._calls = [t for t in self._calls if now - t < 60]
            self._calls.append(time.time())

    async def lifetime(self, puuid: str, region: str,
                       size: int = 200) -> list[dict[str, Any]] | None:
        if not self.enabled:
            return None
        await self._throttle()
        url = f"{HENRIK_BASE}/v1/by-puuid/lifetime/matches/{region}/{puuid}"
        fretta = ({"timeout": aiohttp.ClientTimeout(total=6)}
                  if self.vivo is False else {})
        try:
            async with self.session.get(
                url, headers={"Authorization": self.key},
                params={"mode": "competitive", "size": str(size)}, **fretta,
            ) as r:
                self._risposta(r.status < 500)
                if r.status != 200:
                    LOG.debug("Henrik %s -> http %s", puuid[:8], r.status)
                    return None
                body = await r.json(content_type=None)
        except Exception as exc:
            self._risposta(False)
            LOG.debug("Henrik %s non raggiungibile: %s", puuid[:8], short_error(exc))
            return None

        rows: list[dict[str, Any]] = []
        for m in (body or {}).get("data") or []:
            meta = m.get("meta") or {}
            st = m.get("stats") or {}
            teams = m.get("teams") or {}
            mine = str(st.get("team", "")).lower()
            other = "blue" if mine == "red" else "red"
            my_r, their_r = teams.get(mine), teams.get(other)
            rounds = (my_r or 0) + (their_r or 0)
            shots = st.get("shots") or {}
            score = st.get("score", 0)
            rows.append({
                "matchId": meta.get("id", ""),
                "seasonId": str((meta.get("season") or {}).get("id", "")).lower(),
                "seasonShort": str((meta.get("season") or {}).get("short", "")),
                "map": (meta.get("map") or {}).get("name", "—"),
                "agent": (st.get("character") or {}).get("name", "—"),
                "kills": st.get("kills", 0),
                "deaths": st.get("deaths", 0),
                "assists": st.get("assists", 0),
                "score": score,
                "combatScore": score,
                "rounds": rounds,
                "acs": round(score / rounds, 1) if rounds else 0.0,
                "shots": {"head": shots.get("head", 0),
                          "body": shots.get("body", 0),
                          "leg": shots.get("leg", 0)},
                "won": None if my_r is None or their_r is None else my_r > their_r,
                "startedAt": iso_ms(meta.get("started_at")),
            })
        return rows

    async def mmr_by_act(self, puuid: str,
                         region: str) -> dict[str, dict[str, int]] | None:
        if not self.enabled:
            return None
        await self._throttle()
        url = f"{HENRIK_BASE}/v2/by-puuid/mmr/{region}/{puuid}"
        try:
            async with self.session.get(
                url, headers={"Authorization": self.key},
            ) as r:
                if r.status != 200:
                    return None
                body = await r.json(content_type=None)
        except Exception as exc:
            LOG.debug("Henrik mmr %s: %s", puuid[:8], short_error(exc))
            return None

        fuori: dict[str, dict[str, int]] = {}
        for short, s in ((body or {}).get("data") or {}).get("by_season", {}).items():
            if not isinstance(s, dict) or not s.get("number_of_games"):
                continue
            gradi = [int(s.get("final_rank") or 0)]
            gradi += [int(w.get("tier") or 0) for w in (s.get("act_rank_wins") or [])]
            fuori[short] = {
                "peak": max(gradi),
                "games": int(s.get("number_of_games") or 0),
                "wins": int(s.get("wins") or 0),
            }
        return fuori

    async def rr_samples(self, puuid: str,
                         region: str) -> list[tuple[str, int, int]] | None:
        if not self.enabled:
            return None
        await self._throttle()
        url = f"{HENRIK_BASE}/v1/by-puuid/stored-mmr-history/{region}/{puuid}"
        try:
            async with self.session.get(
                url, headers={"Authorization": self.key},
                params={"size": "1000"},
            ) as r:
                if r.status != 200:
                    return None
                body = await r.json(content_type=None)
        except Exception as exc:
            LOG.debug("Henrik mmr-history %s: %s", puuid[:8], short_error(exc))
            return None

        fuori: list[tuple[str, int, int]] = []
        for m in (body or {}).get("data") or []:
            sid = str((m.get("season") or {}).get("id", "")).lower()
            grado = (m.get("tier") or {}).get("id")
            rr = m.get("ranking_in_tier")
            if sid and grado is not None and rr is not None:
                fuori.append((sid, int(grado), int(rr)))
        return fuori

    async def act_rows(self, puuid: str, region: str,
                       acts: set[str]) -> list[dict[str, Any]] | None:
        rows = await self.lifetime(puuid, region)
        if rows is None:
            return None
        return [r for r in rows if r["seasonId"] in acts]


@dataclass
class Lockfile:
    name: str
    pid: int
    port: int
    password: str
    protocol: str

    @property
    def basic_auth(self) -> str:
        raw = f"riot:{self.password}".encode()
        return "Basic " + base64.b64encode(raw).decode()

    @classmethod
    def read(cls) -> "Lockfile":
        if not LOCKFILE_PATH.exists():
            raise BridgeError("Riot Client non avviato (lockfile assente).")
        parts = LOCKFILE_PATH.read_text(encoding="utf-8").strip().split(":")
        if len(parts) != 5:
            raise BridgeError(f"Lockfile non valido: {len(parts)} campi invece di 5.",
                              f"Invalid lockfile: {len(parts)} fields instead of 5.")
        return cls(parts[0], int(parts[1]), int(parts[2]), parts[3], parts[4])


class RiotClient:

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self.session = session
        self.lock: Lockfile | None = None
        self.puuid = ""
        self.game_name = ""
        self.game_tag = ""
        self.access_token = ""
        self.entitlement = ""
        self.region = ""
        self.shard = ""
        self.client_version = ""
        self._token_at = 0.0
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        self._local_ssl = ctx


    @property
    def local_base(self) -> str:
        assert self.lock is not None
        return f"https://127.0.0.1:{self.lock.port}"

    async def local_get(self, path: str) -> Any:
        assert self.lock is not None
        headers = {"Authorization": self.lock.basic_auth}
        async with self.session.get(
            self.local_base + path, headers=headers, ssl=self._local_ssl
        ) as r:
            r.raise_for_status()
            return await r.json(content_type=None)


    @property
    def pd(self) -> str:
        return f"https://pd.{self.shard}.a.pvp.net"

    @property
    def glz(self) -> str:
        return f"https://glz-{self.region}-1.{self.shard}.a.pvp.net"

    @property
    def shared(self) -> str:
        return f"https://shared.{self.shard}.a.pvp.net"

    async def _remote_headers(self) -> dict[str, str]:
        if time.time() - self._token_at > 45 * 60:
            await self.refresh_tokens()
        return {
            "Authorization": f"Bearer {self.access_token}",
            "X-Riot-Entitlements-JWT": self.entitlement,
            "X-Riot-ClientPlatform": CLIENT_PLATFORM,
            "X-Riot-ClientVersion": self.client_version,
        }

    async def remote_get(self, url: str) -> Any:
        headers = await self._remote_headers()
        async with self.session.get(url, headers=headers) as r:
            if r.status == 404:
                return None
            r.raise_for_status()
            return await r.json(content_type=None)

    async def remote_put(self, url: str, payload: Any) -> Any:
        headers = await self._remote_headers()
        async with self.session.put(url, headers=headers, json=payload) as r:
            if r.status == 404:
                return None
            r.raise_for_status()
            return await r.json(content_type=None)


    async def connect(self) -> None:
        self.lock = Lockfile.read()
        try:
            await self.refresh_tokens()
        except aiohttp.ClientConnectorError:
            raise BridgeError(
                f"Lockfile vecchio, porta {self.lock.port} chiusa. Riavvia il Riot Client.",
                f"Stale lockfile, port {self.lock.port} closed. Restart the Riot Client."
            ) from None
        await self.load_identity()
        await self.detect_region()
        await self.detect_version()
        LOG.info(
            "Collegato come %s#%s  region=%s shard=%s build=%s",
            self.game_name, self.game_tag, self.region, self.shard, self.client_version,
        )

    async def refresh_tokens(self) -> None:
        try:
            data = await self.local_get("/entitlements/v1/token")
        except aiohttp.ClientResponseError as exc:
            if exc.status in (400, 401, 403, 404, 503):
                raise BridgeError("Valorant non è avviato.") from None
            raise
        self.access_token = data["accessToken"]
        self.entitlement = data["token"]
        self.puuid = data.get("subject") or self.puuid
        self._token_at = time.time()

    async def load_identity(self) -> None:
        with contextlib.suppress(Exception):
            s = await self.local_get("/chat/v1/session")
            self.puuid = s.get("puuid") or self.puuid
            self.game_name = s.get("game_name", "")
            self.game_tag = s.get("game_tag", "")

    async def detect_region(self) -> None:
        env_region = os.environ.get("VALO_REGION", "").lower()
        if env_region:
            self.region = env_region
            self.shard = os.environ.get("VALO_SHARD", "").lower() or SHARD_BY_REGION.get(
                env_region, env_region
            )
            return
        m = self._log_search(r"https://glz-([a-z\-]+)-1\.([a-z]+)\.a\.pvp\.net")
        if m and m.group(2) in SHARD_BY_REGION.values():
            self.region, self.shard = m.group(1), m.group(2)
            return
        with contextlib.suppress(Exception):
            rl = await self.local_get("/riotclient/region-locale")
            region, shard = normalize_region(str(rl.get("region", "")).lower())
            if region and shard:
                self.region, self.shard = region, shard
                return
            if region:
                LOG.warning("Regione '%s' dal client non valida per Valorant, "
                            "serve ShooterGame.log.", region)
        raise BridgeError(
            "Regione non rilevata. Entra nel menu di Valorant o imposta VALO_REGION "
            "e VALO_SHARD."
        )

    async def redetect_region(self) -> bool:
        prima = (self.region, self.shard)
        try:
            await self.detect_region()
        except BridgeError:
            return False
        if (self.region, self.shard) == prima:
            return False
        LOG.info("Regione corretta: %s/%s invece di %s/%s",
                 self.region, self.shard, prima[0] or "?", prima[1] or "?")
        return True

    async def detect_version(self) -> None:
        env_v = os.environ.get("VALO_CLIENT_VERSION", "")
        if env_v:
            self.client_version = env_v
            return
        m = self._log_search(r"CI server version: ([\w\.\-]+)")
        if m:
            self.client_version = m.group(1)
            return
        with contextlib.suppress(Exception):
            async with self.session.get("https://valorant-api.com/v1/version") as r:
                d = await r.json()
                self.client_version = d["data"]["riotClientVersion"]
                return
        raise BridgeError("Versione client non rilevata.")

    @staticmethod
    def _log_search(pattern: str) -> "re.Match[str] | None":
        if not SHOOTER_LOG.exists():
            return None
        try:
            text = SHOOTER_LOG.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None
        found = list(re.finditer(pattern, text))
        return found[-1] if found else None


@dataclass
class State:

    bridge: str = "starting"
    error: str | None = None
    error_en: str | None = None
    henrik: bool = False
    henrik_up: bool | None = None
    henrik_key: str = ""
    discord: bool | None = None
    tier_icons: bool = False
    mock: bool = False
    account: dict[str, Any] = field(default_factory=dict)
    live: dict[str, Any] = field(default_factory=dict)
    roster: dict[str, Any] = field(default_factory=dict)
    rank: dict[str, Any] = field(default_factory=dict)
    recent: dict[str, Any] = field(default_factory=dict)
    refreshing: bool = False
    update: dict[str, Any] = field(default_factory=dict)
    matches: list[dict[str, Any]] = field(default_factory=list)
    acts: list[dict[str, Any]] = field(default_factory=list)
    map_art: dict[str, str] = field(default_factory=dict)
    agent_art: dict[str, str] = field(default_factory=dict)
    updated_at: float = 0.0

    def to_json(self) -> dict[str, Any]:
        return {
            "bridge": self.bridge,
            "error": self.error,
            "errorEn": self.error_en or self.error,
            "henrik": self.henrik,
            "henrikUp": self.henrik_up,
            "tierIcons": self.tier_icons,
            "henrikKey": self.henrik_key,
            "discord": self.discord,
            "mock": self.mock,
            "account": self.account,
            "live": self.live,
            "roster": self.roster,
            "rank": self.rank,
            "recent": self.recent,
            "refreshing": self.refreshing,
            "update": self.update,
            "appVersion": APP_VERSION,
            "matches": self.matches,
            "acts": self.acts,
            "mapArt": self.map_art,
            "agentArt": self.agent_art,
            "updatedAt": self.updated_at,
            "log": list(LOG_LINES),
        }


def tier_name(tier: int | None) -> str:
    if tier is None:
        return "—"
    if 0 <= tier < len(TIERS):
        return TIERS[tier]
    return f"Tier {tier}"


def map_name(map_id: str) -> str:
    if not map_id:
        return "—"
    return map_id.rstrip("/").rsplit("/", 1)[-1]


class Tracker:

    def __init__(self, riot: RiotClient, history_size: int = 10,
                 peek: int = PEEK_ACT, henrik: "Henrik | None" = None) -> None:
        self.riot = riot
        self.henrik = henrik or Henrik(riot.session)
        self.history_size = history_size
        self.peek = peek
        self.state = State()
        self.state.henrik = self.henrik.enabled
        self.state.henrik_key = self.henrik.key
        if DISCORD_APP:
            self.state.discord = not DISCORD_OFF.exists()
        self.clients: dict[web.WebSocketResponse, Any] = {}
        self._agents: dict[str, str] = {}
        self._maps: dict[str, str] = {}
        self._queues: dict[str, str] = {}
        self._seasons: dict[str, str] = {}
        self._episodes: dict[str, str] = {}
        self._active_seasons: set[str] = set()
        self._act_start: dict[str, str] = {}
        self._prev_act = ""
        self._row_cache: dict[str, dict[str, Any]] = {}
        self._row_puuid = ""
        self._act_info: dict[str, dict[str, int]] = {}
        self._act_saved: dict[str, dict[str, int]] = {}
        self._last_loop_state = ""
        self._stats_lock = asyncio.Lock()
        self._presence_blind = False
        self._glz_at = 0.0
        self._names: dict[str, str] = {}
        self._tiers: dict[str, dict[str, Any]] = {}
        self._roster_match = ""
        self._roster_loop = ""
        self._party_id = ""
        self._compagni: set[str] = set()
        self._party_match = ""
        self._party_history: dict[str, dict[str, Any]] = {}
        self._presence_party = ""
        self._roster_at = 0.0
        self._match_id = ""
        self._match_loop = ""
        self._match_at = 0.0
        self._last_match_id = ""
        self._pstats: dict[str, dict[str, Any]] = {}
        self._peeked: dict[str, dict[str, dict[str, Any]]] = {}
        self._peek_sem = asyncio.Semaphore(3)
        self._peek_cooldown = 0.0
        self._peek_429 = 0
        self._peek_task: asyncio.Task[None] | None = None
        self.porta = 7890
        self._lobby_ko = 0
        self.rilancia: list[str] = []
        self._incontri: dict[str, dict[str, Any]] = {}
        self._indice: dict[str, list[dict[str, Any]]] = {}
        self._agg_lock = asyncio.Lock()


    async def cerca_aggiornamento(self) -> None:
        while True:
            with contextlib.suppress(asyncio.CancelledError):
                try:
                    await self._chiedi_release()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    LOG.debug("Controllo aggiornamenti non riuscito: %s",
                              short_error(exc))
            await asyncio.sleep(CONTROLLO_OGNI)

    async def _chiedi_release(self) -> None:
        timeout = aiohttp.ClientTimeout(total=20)
        intestazioni = {"Accept": "application/vnd.github+json",
                        "User-Agent": f"valo-readout/{APP_VERSION}"}
        conn = aiohttp.TCPConnector(ssl=remote_ssl())
        async with aiohttp.ClientSession(timeout=timeout, connector=conn,
                                         headers=intestazioni) as s:
            async with s.get(RELEASE_API) as r:
                if r.status != 200:
                    LOG.debug("GitHub ha risposto %s al controllo versione", r.status)
                    return
                dati = await r.json(content_type=None)
        tag = str(dati.get("tag_name") or "")
        if not tag or not piu_recente(tag):
            return
        zip_url = ""
        peso = 0
        for a in dati.get("assets") or []:
            if str(a.get("name", "")).lower().endswith(".zip"):
                zip_url = a.get("browser_download_url") or ""
                peso = int(a.get("size") or 0)
                break
        corpo = str(dati.get("body") or "")
        impronta = ""
        m = re.search(r"valo-readout\.zip\s+SHA-256\s+([0-9A-Fa-f]{64})", corpo)
        if m:
            impronta = m.group(1).upper()
        prima = dict(self.state.update or {})
        self.state.update = {
            "version": tag.lstrip("vV"),
            "have": APP_VERSION,
            "page": dati.get("html_url") or RELEASE_PAGE,
            "zip": zip_url,
            "size": peso,
            "sha": impronta,
            "canInstall": bool(zip_url) and exe_corrente() is not None,
            "state": prima.get("state") or "disponibile",
            "perc": prima.get("perc") or 0,
            "why": prima.get("why") or "",
        }
        if prima.get("version") != self.state.update["version"]:
            LOG.info("Versione %s disponibile (installata: %s)",
                     self.state.update["version"], APP_VERSION)
        await self.push()

    async def _segna(self, stato: str, perc: int = 0, why: str = "") -> None:
        self.state.update["state"] = stato
        self.state.update["perc"] = perc
        self.state.update["why"] = why
        await self.push()

    async def installa_aggiornamento(self, stop: asyncio.Event) -> None:
        if self._agg_lock.locked():
            return
        async with self._agg_lock:
            try:
                await self._installa(stop)
            except asyncio.CancelledError:
                raise
            except BridgeError as exc:
                LOG.warning("Update fallito: %s", exc)
                await self._segna("errore", 0, "zip")
            except Exception as exc:
                LOG.warning("Update fallito: %s", short_error(exc))
                await self._segna("errore", 0, short_error(exc))

    async def _installa(self, stop: asyncio.Event) -> None:
        info = self.state.update or {}
        exe = exe_corrente()
        if exe is None:
            await self._segna("errore", 0, "sorgenti")
            return
        indirizzo = info.get("zip") or ""
        if not da_github(indirizzo):
            await self._segna("errore", 0, "indirizzo")
            return

        cartella = exe.parent
        assaggio = cartella / "valo-readout.prova"
        try:
            assaggio.write_bytes(b"")
            assaggio.unlink()
        except OSError:
            await self._segna("errore", 0, "protetta")
            return

        await self._segna("scarico", 0)
        temporaneo = cartella / "valo-readout.scarico"
        peso = int(info.get("size") or 0)
        preso = 0
        ultimo = 0.0
        sha = hashlib.sha256()
        timeout = aiohttp.ClientTimeout(total=900, sock_read=120)
        conn = aiohttp.TCPConnector(ssl=remote_ssl())
        intestazioni = {"User-Agent": f"valo-readout/{APP_VERSION}"}
        with contextlib.suppress(FileNotFoundError):
            temporaneo.unlink()
        async with aiohttp.ClientSession(timeout=timeout, connector=conn,
                                         headers=intestazioni) as s:
            async with s.get(indirizzo) as r:
                if r.status != 200:
                    await self._segna("errore", 0, f"github {r.status}")
                    return
                if not peso:
                    peso = int(r.headers.get("Content-Length") or 0)
                if peso > SCARICO_MAX:
                    await self._segna("errore", 0, "grosso")
                    return
                troppo = False
                with open(temporaneo, "wb") as f:
                    async for pezzo in r.content.iter_chunked(65536):
                        preso += len(pezzo)
                        if preso > SCARICO_MAX:
                            troppo = True
                            break
                        f.write(pezzo)
                        sha.update(pezzo)
                        if peso and time.time() - ultimo > 0.4:
                            ultimo = time.time()
                            await self._segna("scarico",
                                              min(99, int(preso * 100 / peso)))
                if troppo:
                    temporaneo.unlink(missing_ok=True)
                    await self._segna("errore", 0, "grosso")
                    return

        if peso and preso != peso:
            temporaneo.unlink(missing_ok=True)
            await self._segna("errore", 0, "meta")
            return
        atteso = str(info.get("sha") or "")
        if atteso and sha.hexdigest().upper() != atteso:
            temporaneo.unlink(missing_ok=True)
            await self._segna("errore", 0, "impronta")
            return

        await self._segna("installo", 100)
        nuovo = cartella / "valo-readout.nuovo"
        with contextlib.suppress(FileNotFoundError):
            nuovo.unlink()
        try:
            with zipfile.ZipFile(temporaneo) as z:
                dentro = [n for n in z.namelist()
                          if n.lower().rsplit("/", 1)[-1] == NOME_EXE
                          and "/" not in n.strip("/")]
                if not dentro:
                    raise BridgeError("exe non trovato nello zip",
                                      "exe not found in the zip")
                scritti = 0
                with z.open(dentro[0]) as src, open(nuovo, "wb") as dst:
                    while True:
                        blocco = src.read(1024 * 256)
                        if not blocco:
                            break
                        scritti += len(blocco)
                        if scritti > SCARICO_MAX:
                            raise BridgeError("exe nello zip oltre il limite",
                                              "exe in the zip over the size limit")
                        dst.write(blocco)
        finally:
            temporaneo.unlink(missing_ok=True)

        if nuovo.stat().st_size < 1_000_000:
            nuovo.unlink(missing_ok=True)
            await self._segna("errore", 0, "piccolo")
            return

        avanzo = file_vecchio(exe)
        butta_il_vecchio(exe, tentativi=4)
        try:
            exe.rename(avanzo)
            nuovo.rename(exe)
        except OSError:
            if not exe.exists() and avanzo.exists():
                with contextlib.suppress(OSError):
                    avanzo.rename(exe)
            nuovo.unlink(missing_ok=True)
            await self._segna("errore", 0, "protetta")
            return

        LOG.info("Aggiornato alla versione %s, riavvio.",
                 info.get("version") or "nuova")
        await self._segna("riavvio", 100)
        self.rilancia = [str(exe), "--port", str(self.porta), "--no-browser"]
        asyncio.get_running_loop().call_later(0.8, stop.set)

    def aggiorna_lato(self) -> bool:
        squadra = (self.state.roster or {}).get("myTeam")
        if not squadra:
            return False
        giocati = (self.state.live or {}).get("roundsPlayed")
        atteso = side_label(squadra, giocati,
                            (self.state.roster or {}).get("queueId", ""))
        if atteso and atteso != self.state.roster.get("side"):
            self.state.roster["side"] = atteso
            return True
        return False

    async def push(self) -> None:
        self.aggiorna_lato()
        self.state.henrik_up = self.henrik.vivo
        self.state.updated_at = time.time()
        payload = json.dumps(self.state.to_json())
        for ws, trasporto in list(self.clients.items()):
            try:
                await asyncio.wait_for(ws.send_str(payload), 5)
            except Exception:
                self.clients.pop(ws, None)
                if trasporto is not None:
                    trasporto.abort()

    async def fail(self, message: str, en: str = "") -> None:
        errore = BridgeError(message, en)
        LOG.error("%s", errore)
        self.state.bridge = "error"
        self.state.error = message
        self.state.error_en = errore.en
        await self.push()


    async def scarica_icone(self) -> None:
        if TIER_DIR.is_dir() and any(TIER_DIR.glob("*.png")):
            self.state.tier_icons = True
            return
        async with self.riot.session.get(
            "https://valorant-api.com/v1/competitivetiers"
        ) as r:
            d = await r.json()
        TIER_DIR.mkdir(parents=True, exist_ok=True)
        presi = 0
        for t in d["data"][-1]["tiers"]:
            url = t.get("smallIcon")
            if not url:
                continue
            meta = TIER_DIR / f"{int(t['tier'])}.png"
            if meta.exists():
                continue
            async with self.riot.session.get(url) as r:
                if r.status != 200:
                    continue
                dati = await r.read()
            if len(dati) > 512 * 1024:
                continue
            meta.write_bytes(dati)
            presi += 1
        if presi:
            LOG.info("Icone dei rank scaricate: %d", presi)
        self.state.tier_icons = any(TIER_DIR.glob("*.png"))

    async def load_content(self) -> None:
        with contextlib.suppress(Exception):
            await self.scarica_icone()
        with contextlib.suppress(Exception):
            async with self.riot.session.get(
                "https://valorant-api.com/v1/agents?isPlayableCharacter=true"
            ) as r:
                d = await r.json()
                self._agents = {a["uuid"].lower(): a["displayName"] for a in d["data"]}
                self.state.agent_art = {a["displayName"]: a["displayIcon"]
                                        for a in d["data"]
                                        if arte_valida(a.get("displayIcon"))}
        with contextlib.suppress(Exception):
            async with self.riot.session.get(
                "https://valorant-api.com/v1/gamemodes/queues"
            ) as r:
                d = await r.json()
                for q in d["data"]:
                    chiave = str(q.get("queueId") or "").lower()
                    if chiave and q.get("displayName"):
                        self._queues[chiave] = q["displayName"]
        with contextlib.suppress(Exception):
            async with self.riot.session.get("https://valorant-api.com/v1/maps") as r:
                d = await r.json()
                for m in d["data"]:
                    if m.get("mapUrl"):
                        self._maps[m["mapUrl"].lower()] = m["displayName"]
                    if arte_valida(m.get("listViewIcon")):
                        self.state.map_art[m["displayName"]] = m["listViewIcon"]
        with contextlib.suppress(Exception):
            content = await self.riot.remote_get(
                f"{self.riot.shared}/content-service/v3/content"
            )
            episodio = ""
            for s in (content or {}).get("Seasons", []):
                sid = s["ID"].lower()
                self._seasons[sid] = s.get("Name", s["ID"])
                if s.get("IsActive"):
                    self._active_seasons.add(sid)
                if str(s.get("Type") or "").lower() == "episode":
                    episodio = s.get("Name", "")
                else:
                    self._act_start[sid] = s.get("StartTime") or ""
                    if episodio:
                        self._episodes[sid] = episodio
            ordine = sorted(self._act_start, key=self._act_start.get)
            attivi = [i for i, sid in enumerate(ordine) if sid in self._active_seasons]
            self._prev_act = ordine[attivi[0] - 1] if attivi and attivi[0] else ""
        with contextlib.suppress(Exception):
            async with self.riot.session.get(
                "https://valorant-api.com/v1/seasons"
            ) as r:
                d = await r.json()
            names = {s["uuid"].lower(): s.get("displayName", "")
                     for s in d["data"]}
            for s in d["data"]:
                uid = s["uuid"].lower()
                if s.get("displayName"):
                    self._seasons.setdefault(uid, s["displayName"])
                parent = str(s.get("parentUuid") or "").lower()
                if parent and names.get(parent):
                    self._episodes[uid] = names[parent]


    @staticmethod
    def _leggi(percorso: Path) -> dict[str, dict[str, Any]]:
        data = json.loads(percorso.read_text(encoding="utf-8"))
        versione = data.get("v")
        if versione == ROW_CACHE_VERSION:
            return data.get("accounts") or {}
        if versione == 2:
            return {p: {"rows": r, "acts": {}}
                    for p, r in (data.get("accounts") or {}).items()}
        if data.get("puuid"):
            return {data["puuid"]: {"rows": data.get("rows") or {},
                                    "acts": {}}}
        raise ValueError(f"formato {versione!r}")

    @classmethod
    def _read_row_file(cls) -> dict[str, dict[str, Any]]:
        if not CACHE_FILE.exists():
            return {}
        try:
            return cls._leggi(CACHE_FILE)
        except OSError:
            raise
        except Exception:
            scarto = CACHE_FILE.with_name(
                f"matches.corrupt-{int(time.time())}.json")
            os.replace(CACHE_FILE, scarto)
            LOG.warning("matches.json corrotto, spostato in %s", scarto.name)
        if not BACKUP_FILE.exists():
            return {}
        dati = cls._leggi(BACKUP_FILE)
        scrivi_intero(CACHE_FILE, BACKUP_FILE.read_text(encoding="utf-8"))
        LOG.warning("matches.json ripristinato dal backup")
        return dati

    def _fai_backup(self, tutti: dict[str, dict[str, Any]]) -> None:
        with contextlib.suppress(Exception):
            if not CACHE_FILE.exists():
                return
            partite = sum(len(a.get("rows") or {}) for a in tutti.values())
            if BACKUP_FILE.exists():
                if time.time() - BACKUP_FILE.stat().st_mtime < BACKUP_OGNI:
                    return
                salvate = 0
                with contextlib.suppress(Exception):
                    salvate = sum(len(a.get("rows") or {})
                                  for a in self._leggi(BACKUP_FILE).values())
                if partite < salvate:
                    LOG.warning("matches.json ha %d partite, il backup %d. "
                                "Backup non aggiornato.", partite, salvate)
                    return
            scrivi_intero(BACKUP_FILE, CACHE_FILE.read_text(encoding="utf-8"))

    def load_row_cache(self) -> None:
        self._row_puuid = ""
        self._row_cache, self._act_saved, self._incontri = {}, {}, {}
        self._party_history = {}
        self._rifai_indice()
        try:
            tutti = self._read_row_file()
        except Exception as exc:
            LOG.warning("matches.json non letto (%s)", type(exc).__name__)
            return
        self._row_puuid = self.riot.puuid
        self._fai_backup(tutti)
        with contextlib.suppress(Exception):
            mio = tutti.get(self.riot.puuid) or {}
            self._party_history = mio.get("partyHistory") or {}
            self._row_cache = mio.get("rows") or {}
            self._act_saved = mio.get("acts") or {}
            tutti_gli_incontri = mio.get("met") or {}
            self._incontri = {
                k: v for k, v in tutti_gli_incontri.items()
                if str(v.get("queue") or "").lower() == CODA_INCONTRI}
            scartate = len(tutti_gli_incontri) - len(self._incontri)
            self._rifai_indice()
            if scartate:
                LOG.info("Tolte %d lobby non ranked dagli incontri", scartate)
                self._save_row_cache()
            if self._row_cache:
                LOG.info("Cache partite: %d", len(self._row_cache))
            if self._incontri:
                LOG.info("Incontri salvati: %d partite, %d giocatori",
                         len(self._incontri), len(self._indice))

    def _rifai_indice(self) -> None:
        indice: dict[str, list[dict[str, Any]]] = {}
        for mid, lob in self._incontri.items():
            if str(lob.get("queue") or "").lower() != CODA_INCONTRI:
                continue
            if lob.get("won") is None:
                continue
            for pu, alleato in (lob.get("p") or {}).items():
                indice.setdefault(pu, []).append({
                    "matchId": mid,
                    "at": lob.get("at") or 0,
                    "map": lob.get("map") or "",
                    "queue": lob.get("queue") or "",
                    "ally": bool(alleato),
                    "agent": (lob.get("agents") or {}).get(pu),
                    "won": lob.get("won"),
                })
        for v in indice.values():
            v.sort(key=lambda x: (x["at"], x["matchId"]), reverse=True)
        self._indice = indice

    def ricorda_lobby(self, match_id: str, players: list[dict[str, Any]],
                      meta: dict[str, Any]) -> None:
        if not match_id or not self.riot.puuid:
            return
        coda = str(meta.get("queueId") or "").lower()
        if coda != CODA_INCONTRI:
            return
        gente = {p["puuid"]: 1 if p["ally"] else 0
                 for p in players if p.get("puuid") and not p.get("me")}
        if not gente:
            return
        prima = self._incontri.get(match_id) or {}
        agents = dict(prima.get("agents") or {})
        agents.update({p["puuid"]: p["agent"] for p in players
                       if p.get("puuid") in gente and p.get("locked")
                       and p.get("agent") not in (None, "", "—")})
        nuova = {
            "agents": agents,
            "at": prima.get("at") or int(time.time() * 1000),
            "map": meta.get("map") or prima.get("map") or "",
            "queue": meta.get("queueId") or prima.get("queue") or "",
            "won": prima.get("won"),
            "p": gente,
        }
        if prima == nuova:
            return
        self._incontri[match_id] = nuova
        if len(self._incontri) > INCONTRI_MAX:
            ordinate = sorted(self._incontri.items(),
                              key=lambda kv: kv[1].get("at") or 0)
            for mid, _ in ordinate[:len(self._incontri) - INCONTRI_MAX]:
                self._incontri.pop(mid, None)
        self._rifai_indice()
        self._save_row_cache()

    def ricorda_gruppi(self, mid: str, owner: str, det: dict[str, Any]) -> bool:
        if not owner or owner != self._row_puuid or owner != self.riot.puuid:
            return False
        info = det.get("matchInfo") or {}
        if info.get("matchId") != mid or not info.get("isCompleted"):
            return False
        players = det.get("players") or []
        if not any(p.get("subject") == owner for p in players):
            return False
        gruppi: dict[tuple[str, str], set[str]] = {}
        for p in players:
            party = p.get("partyId")
            team, uid = p.get("teamId"), p.get("subject")
            if (not uid or not team or not isinstance(party, str)
                    or not party.strip("0- ") or p.get("isObserver")):
                continue
            gruppi.setdefault((team, party), set()).add(uid)
        self._party_history[mid] = {
            "at": info.get("gameStartMillis") or 0,
            "groups": [sorted(g) for g in gruppi.values() if 2 <= len(g) <= 3],
        }
        if len(self._party_history) > PARTY_HISTORY_MAX:
            oldest = min(self._party_history, key=lambda k: self._party_history[k]["at"])
            del self._party_history[oldest]
        return True

    def gruppi_probabili(self, players: list[dict[str, Any]], mid: str) -> None:
        for ally in (True, False):
            lato = {p["puuid"]: p for p in players if p["ally"] == ally
                    and not (p["me"] or p["party"] or p["incognito"])}
            if len(lato) < 2:
                continue
            candidati: dict[tuple[str, ...], int] = {}
            for partita, dati in self._party_history.items():
                if partita == mid:
                    continue
                for gruppo in dati["groups"]:
                    if all(uid in lato for uid in gruppo):
                        chiave = tuple(gruppo)
                        candidati[chiave] = max(candidati.get(chiave, 0), dati["at"])
            scelti = []
            usati: set[str] = set()
            for gruppo in sorted(candidati, key=lambda g: (-len(g), -candidati[g], g)):
                if usati.isdisjoint(gruppo):
                    scelti.append(gruppo)
                    usati.update(gruppo)
            for i, gruppo in enumerate(scelti):
                for uid in gruppo:
                    lato[uid]["pastGroup"] = {
                        "size": len(gruppo), "label": chr(65 + i) if len(scelti) > 1 else "",
                    }

    def _segna_esiti(self) -> None:
        cambiato = False
        for mid, lob in self._incontri.items():
            if lob.get("won") is not None:
                continue
            riga = self._row_cache.get(mid)
            if isinstance(riga, dict) and riga.get("won") is not None:
                lob["won"] = bool(riga["won"])
                cambiato = True
        limite = (time.time() - INCONTRI_ATTESA) * 1000
        scadute = [mid for mid, lob in self._incontri.items()
                   if lob.get("won") is None and (lob.get("at") or 0) < limite]
        for mid in scadute:
            self._incontri.pop(mid, None)
        if scadute:
            LOG.info("Tolte %d lobby mai finite (dodge o remake)", len(scadute))
            cambiato = True
        if cambiato:
            self._rifai_indice()
            self._save_row_cache()

    def _visto_prima(self, puuid: str, escluso: str) -> dict[str, Any] | None:
        storia = [x for x in self._indice.get(puuid, [])
                  if x["matchId"] != escluso]
        if not storia:
            return None
        vinte = sum(1 for x in storia if x["won"] is True)
        perse = sum(1 for x in storia if x["won"] is False)
        ultima = storia[0]
        return {
            "times": len(storia),
            "ally": sum(1 for x in storia if x["ally"]),
            "enemy": sum(1 for x in storia if not x["ally"]),
            "won": vinte,
            "lost": perse,
            "lastAt": ultima["at"],
            "lastMap": ultima["map"],
            "lastAlly": ultima["ally"],
            "lastWon": ultima["won"],
            "list": [{"at": x["at"], "map": x["map"], "ally": x["ally"],
                      "won": x["won"], "agent": x["agent"]}
                     for x in storia[:DETTAGLI_INCONTRI]],
        }

    def load_peek_cache(self) -> None:
        with contextlib.suppress(Exception):
            data = json.loads(PEEK_CACHE_FILE.read_text(encoding="utf-8"))
            if data.get("v") == CACHE_VERSION:
                self._peeked = data.get("matches") or {}
                LOG.info("Cache lobby: %d partite", len(self._peeked))

    def _save_peek_cache(self) -> None:
        with contextlib.suppress(Exception):
            rows = self._peeked
            if len(rows) > PEEK_CACHE_MAX:
                rows = dict(list(rows.items())[-PEEK_CACHE_MAX:])
                self._peeked = rows
            PEEK_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            PEEK_CACHE_FILE.write_text(
                json.dumps({"v": CACHE_VERSION, "matches": rows}), encoding="utf-8")

    def _save_row_cache(self) -> None:
        if not self.riot.puuid:
            return
        try:
            if self._row_puuid != self.riot.puuid:
                self.load_row_cache()
                if self._row_puuid != self.riot.puuid:
                    return
            tutti = self._read_row_file()
            mio = tutti.get(self.riot.puuid) or {}
            for mid, riga in (mio.get("rows") or {}).items():
                self._row_cache.setdefault(mid, riga)
            acts = dict(mio.get("acts") or {})
            acts.update(self._act_saved)
            tutti[self.riot.puuid] = {"rows": self._row_cache, "acts": acts,
                                      "met": self._incontri, "partyHistory": self._party_history}
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            scrivi_intero(CACHE_FILE, json.dumps(
                {"v": ROW_CACHE_VERSION, "accounts": tutti}))
        except Exception as exc:
            LOG.warning("matches.json non salvato (%s)", type(exc).__name__)

    def queue_label(self, queue: str, flow: str = "") -> str:
        if str(flow or "").lower() == "shootingrange":
            return "Practice"
        chiave = str(queue or "").lower()
        return (self._queues.get(chiave)
                or QUEUE_LABELS.get(chiave, queue or "—"))

    def map_label(self, path: str) -> str:
        if not path:
            return "—"
        return self._maps.get(path.lower().rstrip("/")) or map_name(path)

    def agent_name(self, uuid: str) -> str:
        return self._agents.get((uuid or "").lower(), "—")

    def season_name(self, uuid: str) -> str:
        key = (uuid or "").lower()
        act = self._seasons.get(key)
        if not act:
            return "act sconosciuto"
        episode = self._episodes.get(key)
        return f"{episode} // {act}" if episode else act


    @staticmethod
    def _season_info(mmr: dict[str, Any]) -> dict[str, dict[str, int]]:
        comp = ((mmr.get("QueueSkills") or {}).get("competitive")) or {}
        fuori: dict[str, dict[str, int]] = {}
        for sid, entry in (comp.get("SeasonalInfoBySeasonID") or {}).items():
            gradi = [int(entry.get("CompetitiveTier") or 0)]
            gradi += [int(k) for k in (entry.get("WinsByTier") or {})]
            fuori[sid.lower()] = {
                "peak": max(gradi),
                "games": int(entry.get("NumberOfGames") or 0),
                "wins": int(entry.get("NumberOfWinsWithPlacements")
                            or entry.get("NumberOfWins") or 0),
            }
        return fuori

    async def refresh_rank(self) -> None:
        mmr = await self.riot.remote_get(
            f"{self.riot.pd}/mmr/v1/players/{self.riot.puuid}"
        )
        if not mmr:
            return
        self._act_info = self._season_info(mmr)

        comp = (mmr.get("QueueSkills") or {}).get("competitive") or {}
        seasons = comp.get("SeasonalInfoBySeasonID") or {}

        read = self._read_mmr(mmr)
        current_tier, current_rr = read["tier"], read["rr"]
        peak_tier = read["peak"] or 0
        act_wins = act_games = 0

        current = None
        for sid, info in seasons.items():
            if sid.lower() in self._active_seasons:
                current = info
                break
        if current is None and seasons:
            current = max(seasons.values(), key=lambda i: i.get("NumberOfGames", 0))
        if current:
            act_wins = (current.get("NumberOfWinsWithPlacements")
                        or current.get("NumberOfWins", 0))
            act_games = current.get("NumberOfGames", 0)
            if current_tier in (None, 0):
                current_tier = current.get("CompetitiveTier") or current_tier
                current_rr = current.get("RankedRating") or current_rr

        self.state.rank = {
            "tier": current_tier,
            "tierName": tier_name(current_tier),
            "rr": current_rr,
            "peakTier": peak_tier or None,
            "peakTierName": tier_name(peak_tier) if peak_tier else "—",
            "peakSeason": read["peakAct"],
            "actWins": act_wins,
            "actGames": act_games,
            "actName": next((self.season_name(k) for k in seasons
                             if k.lower() in self._active_seasons), ""),
            "maxTier": len(TIERS) - 1,
        }


    async def competitive_history(self, puuid: str,
                                  limit: int | None = None) -> list[str]:
        ids: list[str] = []
        total = None
        while total is None or len(ids) < total:
            if limit and len(ids) >= limit:
                break
            lo = len(ids)
            try:
                page = await self.riot.remote_get(
                    f"{self.riot.pd}/match-history/v1/history/{puuid}"
                    f"?startIndex={lo}&endIndex={lo + 20}&queue=competitive"
                )
            except Exception as exc:
                LOG.debug("History di %s finita a %d (%s)",
                          puuid[:8], lo, short_error(exc))
                break
            entries = (page or {}).get("History") or []
            if not entries:
                break
            if total is None:
                total = (page or {}).get("Total") or len(entries)
            ids += [e["MatchID"] for e in entries if e.get("MatchID")]
            if len(ids) >= (total or 0) or len(ids) > 600:
                break
        return ids[:limit] if limit else ids

    async def refresh_matches(self) -> None:
        puuid = self.riot.puuid
        try:
            ids = await self.competitive_history(puuid)
        except Exception as exc:
            LOG.warning("Cronologia competitive non leggibile: %s", short_error(exc))
            return

        rr_by_match: dict[str, dict[str, Any]] = {}
        for lo in (0, 20):
            try:
                upd = await self.riot.remote_get(
                    f"{self.riot.pd}/mmr/v1/players/{puuid}/competitiveupdates"
                    f"?startIndex={lo}&endIndex={lo + 20}&queue=competitive"
                )
            except Exception as exc:
                LOG.debug("competitiveupdates finiti a %d (%s)", lo, short_error(exc))
                break
            voci = (upd or {}).get("Matches") or []
            if not voci:
                break
            for m in voci:
                delta = m.get("RankedRatingEarned")
                if delta is None:
                    delta = m.get("RankedRatingEarnedTotal")
                rr_by_match[m.get("MatchID", "")] = {
                    "delta": delta,
                    "tier": m.get("TierAfterUpdate"),
                    "rr": m.get("RankedRatingAfterUpdate"),
                }

        rows: list[dict[str, Any]] = []
        for match_id in ids:
            try:
                row = await self._match_row_cached(match_id, puuid)
            except Exception as exc:
                LOG.warning("Match %s non leggibile: %s", match_id[:8], exc)
                continue
            if not row:
                continue
            if row.get("seasonId", "") not in self._active_seasons:
                continue
            agg_rr = rr_by_match.get(match_id) or {}
            row["rrDelta"] = agg_rr.get("delta")
            if agg_rr.get("rr") is not None:
                row["tierAfter"] = agg_rr.get("tier")
                row["rrAfter"] = agg_rr.get("rr")
                salvata = self._row_cache.get(match_id)
                if salvata is not None:
                    salvata["tierAfter"] = agg_rr.get("tier")
                    salvata["rrAfter"] = agg_rr.get("rr")
            rows.append(row)

        merged = {r["matchId"]: r for r in rows}
        for match_id, row in self._row_cache.items():
            if (row.get("seasonId") in self._active_seasons
                    and not row.get("src") and match_id not in merged):
                merged[match_id] = row
        rows = sorted(merged.values(),
                      key=lambda r: r.get("startedAt") or 0, reverse=True)

        self._save_row_cache()
        self.state.matches = rows[:self.history_size]

        tutte = None
        if self.henrik.enabled:
            tutte = await self.henrik.lifetime(puuid, self.riot.region, size=1000)
        act_rows = (None if tutte is None else
                    [r for r in tutte if r["seasonId"] in self._active_seasons])

        info = {**self._act_saved, **self._act_info}
        if tutte:
            per_sigla = await self.henrik.mmr_by_act(puuid, self.riot.region)
            if per_sigla:
                sigla_a_id = {r["seasonShort"]: r["seasonId"]
                              for r in tutte if r.get("seasonShort")}
                for sigla, v in per_sigla.items():
                    sid = sigla_a_id.get(sigla)
                    if sid and sid not in info:
                        info[sid] = v
        campioni: list[tuple[str, int, int]] = [
            (str(r.get("seasonId") or ""), int(r["tierAfter"]), int(r["rrAfter"]))
            for r in self._row_cache.values()
            if r.get("rrAfter") is not None and r.get("tierAfter")
        ]
        if tutte:
            campioni += await self.henrik.rr_samples(puuid, self.riot.region) or []

        for r in (tutte or []):
            mid = r.get("matchId")
            if mid and mid not in self._row_cache:
                self._row_cache[mid] = {**r, "src": "arch"}

        self._act_saved = info
        self._save_row_cache()
        self.state.acts = self._by_act(tutte or [], rows, info, campioni)

        n_arch = len(act_rows or [])
        if act_rows:
            unione = {r["matchId"]: r for r in act_rows if r.get("matchId")}
            aggiunte = 0
            for r in rows:
                if r.get("matchId") and r["matchId"] not in unione:
                    unione[r["matchId"]] = r
                    aggiunte += 1
            self.state.recent = self._aggregate(list(unione.values()))
            self.state.recent["source"] = "archivio" if not aggiunte else "unione"
        else:
            self.state.recent = self._aggregate(rows, self.state.rank)
            self.state.recent["source"] = "riot"
        self.state.recent["actGames"] = self.state.rank.get("actGames") or 0

        LOG.info("Act in corso: %d da Riot, %d da HenrikDev, medie su %d "
                 "(Riot ne riporta %d)", len(rows), n_arch,
                 self.state.recent.get("games", 0),
                 self.state.recent["actGames"])

    async def _match_row_cached(self, match_id: str, puuid: str
                                ) -> dict[str, Any] | None:
        hit = self._row_cache.get(match_id)
        if hit is not None and not hit.get("src"):
            return dict(hit)
        row = await self._match_row(match_id, puuid)
        if row:
            self._row_cache[match_id] = row
        elif hit is not None:
            return dict(hit)
        return dict(row) if row else None

    async def _match_row(
        self, match_id: str, puuid: str
    ) -> dict[str, Any] | None:
        det = await self.riot.remote_get(
            f"{self.riot.pd}/match-details/v1/matches/{match_id}"
        )
        if not det:
            return None

        me = next(
            (p for p in det.get("players", []) if p.get("subject") == puuid), None
        )
        if not me:
            return None

        self.ricorda_gruppi(match_id, puuid, det)
        st = me.get("stats") or {}
        rounds = st.get("roundsPlayed") or 0
        kills = st.get("kills", 0)
        deaths = st.get("deaths", 0)
        assists = st.get("assists", 0)
        score = st.get("score", 0)

        head = body = leg = 0
        for rnd in det.get("roundResults", []):
            for ps in rnd.get("playerStats", []):
                if ps.get("subject") != puuid:
                    continue
                for dmg in ps.get("damage", []):
                    head += dmg.get("headshots", 0)
                    body += dmg.get("bodyshots", 0)
                    leg += dmg.get("legshots", 0)

        my_team = me.get("teamId")
        won = None
        my_score = their_score = None
        squadre = det.get("teams") or []
        for team in squadre:
            if team.get("teamId") == my_team:
                won = bool(team.get("won"))
                my_score = team.get("roundsWon")
            else:
                their_score = team.get("roundsWon")
        if not any(t.get("won") for t in squadre):
            won = None

        info = det.get("matchInfo") or {}
        return {
            "matchId": match_id,
            "seasonId": str(info.get("seasonId", "")).lower(),
            "map": self.map_label(info.get("mapId", "")),
            "agent": self.agent_name(me.get("characterId", "")),
            "kills": kills,
            "deaths": deaths,
            "assists": assists,
            "acs": round(score / rounds, 1) if rounds else 0.0,
            "combatScore": score,
            "rounds": rounds,
            "shots": {"head": head, "body": body, "leg": leg},
            "won": won,
            "score": [my_score, their_score],
            "startedAt": info.get("gameStartMillis"),
        }

    @staticmethod
    def _aggregate(rows: list[dict[str, Any]],
                   rank: dict[str, Any] | None = None) -> dict[str, Any]:
        if not rows:
            return {}
        k = sum(r["kills"] for r in rows)
        d = sum(r["deaths"] for r in rows)
        a = sum(r["assists"] for r in rows)
        rounds = sum(r["rounds"] for r in rows) or 1
        head = sum(r["shots"]["head"] for r in rows)
        shots = head + sum(r["shots"]["body"] + r["shots"]["leg"] for r in rows)
        wins = sum(1 for r in rows if r["won"] is True)
        decided = sum(1 for r in rows if r["won"] is not None) or 1
        combat = sum(r.get("combatScore", r["acs"] * r["rounds"]) for r in rows)

        best_agent, best_kda = Tracker._best_agent(rows, 2)

        act_games = (rank or {}).get("actGames") or 0
        act_wins = (rank or {}).get("actWins") or 0
        if act_games and act_wins <= act_games:
            win_rate, shown_w, shown_l = (round(act_wins / act_games * 100),
                                          act_wins, act_games - act_wins)
        else:
            act_games = 0
            win_rate, shown_w, shown_l = (round(wins / decided * 100),
                                          wins, decided - wins)

        by_map: dict[str, dict[str, Any]] = {}
        for r in rows:
            m = by_map.setdefault(r.get("map") or "—", {
                "games": 0, "wins": 0, "losses": 0,
                "k": 0, "d": 0, "a": 0, "combat": 0, "rounds": 0,
                "head": 0, "shots": 0,
            })
            m["games"] += 1
            if r["won"] is True:
                m["wins"] += 1
            elif r["won"] is False:
                m["losses"] += 1
            m["k"] += r["kills"]
            m["d"] += r["deaths"]
            m["a"] += r["assists"]
            m["combat"] += r.get("combatScore", r["acs"] * r["rounds"])
            m["rounds"] += r["rounds"]
            colpi = r.get("shots") or {}
            m["head"] += colpi.get("head", 0)
            m["shots"] += (colpi.get("head", 0) + colpi.get("body", 0)
                           + colpi.get("leg", 0))

        maps = []
        for name, m in by_map.items():
            agente, _ = Tracker._best_agent(
                [r for r in rows if (r.get("map") or "—") == name], 1)
            maps.append({
                "map": name,
                "games": m["games"],
                "wins": m["wins"],
                "losses": m["losses"],
                "winRate": round(m["wins"] / (m["wins"] + m["losses"]) * 100)
                           if (m["wins"] + m["losses"]) else None,
                "kd": round(m["k"] / (m["d"] or 1), 2),
                "kda": round((m["k"] + m["a"]) / (m["d"] or 1), 2),
                "acs": round(m["combat"] / m["rounds"]) if m["rounds"] else None,
                "hs": round(m["head"] / m["shots"] * 100, 1) if m["shots"] else None,
                "bestAgent": agente,
            })
        maps.sort(key=lambda x: (-(x["winRate"] or 0), -x["games"], x["map"]))
        best_map = next((x for x in maps if x["wins"] + x["losses"] >= 3), None)

        return {
            "games": len(rows),
            "actGames": act_games,
            "maps": maps,
            "kills": k,
            "deaths": d,
            "assists": a,
            "kd": round(k / (d or 1), 2),
            "kda": round((k + a) / (d or 1), 2),
            "acs": round(combat / rounds, 1),
            "hs": round(head / shots * 100, 1) if shots else 0.0,
            "winRate": win_rate,
            "wins": shown_w,
            "losses": shown_l,
            "killsPerRound": round(k / rounds, 2),
            "bestAgent": best_agent,
            "bestAgentKda": best_kda,
            "bestMap": best_map["map"] if best_map else "",
            "bestMapWr": best_map["winRate"] if best_map else None,
        }

    @staticmethod
    def _best_agent(rows: list[dict[str, Any]],
                    minimo: int) -> tuple[str, float | None]:
        by_agent: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_agent.setdefault(r["agent"], []).append(r)
        best_agent, best_kda = "", -1.0
        for agent, group in by_agent.items():
            if len(group) < minimo:
                continue
            gk = sum(x["kills"] for x in group)
            ga = sum(x["assists"] for x in group)
            gd = sum(x["deaths"] for x in group) or 1
            kda = (gk + ga) / gd
            if kda > best_kda:
                best_agent, best_kda = agent, kda
        return best_agent, round(best_kda, 2) if best_agent else None

    @staticmethod
    def _peak_rr(sid: str, picco: int,
                 campioni: list[tuple[str, int, int]]) -> int | None:
        if picco < 24:
            return None
        valori = [rr for s, t, rr in campioni if s == sid and t == picco]
        return max(valori) if valori else None

    def _by_act(self, esterne: list[dict[str, Any]], locali: list[dict[str, Any]],
                info: dict[str, dict[str, int]],
                campioni: list[tuple[str, int, int]]) -> list[dict[str, Any]]:
        per: dict[str, dict[str, dict[str, Any]]] = {}
        for r in (*esterne, *locali, *self._row_cache.values()):
            sid = str(r.get("seasonId") or "").lower()
            if sid and r.get("matchId"):
                per.setdefault(sid, {})[r["matchId"]] = r

        fuori: list[dict[str, Any]] = []
        for sid, righe in per.items():
            dati = info.get(sid) or {}
            agg = self._aggregate(list(righe.values()),
                                  {"actGames": dati.get("games") or 0,
                                   "actWins": dati.get("wins") or 0})
            if not agg.get("games"):
                continue
            picco = dati.get("peak") or 0
            fuori.append({
                "season": sid,
                "name": self.season_name(sid),
                "at": max((x.get("startedAt") or 0) for x in righe.values()),
                "peakTier": picco or None,
                "peakTierName": tier_name(picco) if picco else "—",
                "peakRR": self._peak_rr(sid, picco, campioni),
                **{k: agg[k] for k in ("games", "actGames", "wins", "losses",
                                       "winRate", "kd", "kda", "acs", "hs",
                                       "bestAgent")},
            })
        fuori.sort(key=lambda a: a["at"], reverse=True)
        return fuori

    async def resync_identity(self) -> bool:
        old = self.riot.puuid
        self.riot.lock = Lockfile.read()
        await self.riot.refresh_tokens()
        await self.riot.load_identity()
        if not self.riot.puuid or self.riot.puuid == old:
            return False

        LOG.info("Cambio account: %s#%s",
                 self.riot.game_name, self.riot.game_tag)
        await self.riot.detect_region()
        self.state.account = {
            "name": self.riot.game_name,
            "tag": self.riot.game_tag,
            "region": self.riot.region,
        }
        self._row_cache.clear()
        self._party_match = ""
        self._compagni.clear()
        self._presence_party = ""
        self.state.live = {}
        self.forget_roster()
        self.state.matches = []
        self.state.recent = {}
        self.state.rank = {}
        self._last_loop_state = ""
        self._match_at = 0.0
        self._presence_blind = False
        self.load_row_cache()
        return True

    async def refresh_stats(self, reason: str = "", muto: bool = False) -> None:
        if self._stats_lock.locked():
            return
        async with self._stats_lock:
            if muto:
                LOG.debug("Aggiorno statistiche (%s)", reason)
            elif reason:
                LOG.info("Aggiorno statistiche (%s)", reason)
            else:
                LOG.info("Aggiorno statistiche")
            self.state.refreshing = True
            await self.push()
            with contextlib.suppress(Exception):
                if await self.resync_identity():
                    self.state.bridge = "connected"
                    self.state.error = None
                    await self.push()
            frenate = 0
            regione_riprovata = False
            while True:
                try:
                    await self.refresh_rank()
                    await self.refresh_matches()
                    self.state.error = None
                    break
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    if (isinstance(exc, aiohttp.ClientResponseError)
                            and exc.status == 429 and frenate < 3):
                        frenate += 1
                        pausa = attesa_429(exc, frenate)
                        LOG.info("Rate limit Riot (429), riprovo tra %.0fs (%d/3)",
                                 pausa, frenate)
                        await asyncio.sleep(pausa)
                        continue
                    if not regione_riprovata and await self.riot.redetect_region():
                        regione_riprovata = True
                        self.state.account["region"] = self.riot.region
                        continue
                    if muto:
                        LOG.debug("Aggiornamento statistiche fallito: %s", exc)
                        break
                    LOG.warning("Aggiornamento statistiche fallito: %s", exc)
                    self.state.error = f"Statistiche non aggiornate: {exc}"
                    self.state.error_en = f"Stats not refreshed: {getattr(exc, 'en', exc)}"
                    break
            await self.push()
            with contextlib.suppress(Exception):
                await self.refresh_roster(force=True)
            self.state.refreshing = False
            await self.push()


    @staticmethod
    def _decode_presence(value: str) -> dict[str, Any]:
        try:
            data = json.loads(base64.b64decode(value + "=" * (-len(value) % 4)))
        except (ValueError, TypeError):
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _party_info(data: dict[str, Any]) -> tuple[str, int | None]:
        nested = data.get("partyPresenceData")
        if not isinstance(nested, dict):
            nested = {}
        pid = nested.get("partyId") or data.get("partyId") or ""
        if not isinstance(pid, str) or not pid.strip("0- "):
            pid = ""
        match = data.get("matchPresenceData")
        size = nested.get("partySize") or data.get("partySize")
        if size is None and isinstance(match, dict):
            size = match.get("partySize")
        return pid, size if type(size) is int and size > 0 else None

    def _apply_presence(self, data: dict[str, Any]) -> bool:
        if not data:
            return False
        livelli = [data] + [v for k in ("matchPresenceData", "partyPresenceData")
                            if isinstance(v := data.get(k), dict)]
        pid, size = self._party_info(data)
        if (pid and pid != self._presence_party) or size == 1:
            self._compagni.clear()
        if pid or not self._compagni:
            self._presence_party = pid

        def campo(nome, default=""):
            return next((v for d in livelli
                         if (v := d.get(nome)) not in (None, "")), default)

        loop = campo("sessionLoopState")
        if not loop:
            if not self._presence_blind:
                LOG.info("sessionLoopState assente dalla presenza, uso core-game "
                         "e pregame.")
                self._presence_blind = True
            return False
        self._presence_blind = False
        queue = campo("queueId")
        ally = campo("partyOwnerMatchScoreAllyTeam", None)
        enemy = campo("partyOwnerMatchScoreEnemyTeam", None)

        prima = self.state.live or {}
        self.state.live = {
            "loopState": loop,
            "queueId": queue,
            "searching": campo("partyState") == "MATCHMAKING",
            "loopLabel": STATE_LABELS.get(loop, loop or "—"),
            "queue": self.queue_label(queue, campo("provisioningFlow")),
            "map": self.map_label(campo("matchMap")),
            "partySize": size,
            "provisioning": campo("provisioningFlow"),
            "score": [ally, enemy] if loop == "INGAME" else None,
            "roundsPlayed": (ally or 0) + (enemy or 0) if loop == "INGAME" else None,
        }

        cambio_fase = loop != self._last_loop_state
        changed = cambio_fase or prima.get("partySize") != size
        if prima.get("roundsPlayed") != self.state.live.get("roundsPlayed"):
            self.aggiorna_lato()
            changed = True
        if cambio_fase:
            LOG.info("Stato partita: %s -> %s", self._last_loop_state or "?", loop)
            if loop == "MENUS" and self._last_loop_state in ("INGAME", "PREGAME"):
                self.forget_roster()
                self.programma_fine_partita()
        self._last_loop_state = loop
        return changed

    def programma_fine_partita(self) -> None:
        owner, mid = self.riot.puuid, self._party_match
        self._party_match = ""
        asyncio.create_task(self._refresh_after_match(owner, mid))

    async def _refresh_after_match(self, owner: str, mid: str) -> None:
        await asyncio.sleep(6)
        if self.riot.puuid != owner:
            return
        await self.refresh_stats("fine partita")
        if not mid:
            return
        for delay in (0, 20):
            if delay:
                await asyncio.sleep(delay)
            if owner != self._row_puuid or owner != self.riot.puuid or mid in self._party_history:
                return
            try:
                det = await self.riot.remote_get(f"{self.riot.pd}/match-details/v1/matches/{mid}")
                if det and self.ricorda_gruppi(mid, owner, det):
                    self._save_row_cache()
                    roster = self.state.roster
                    if roster.get("loop") == "INGAME" and roster.get("matchId") != mid:
                        self._aggiorna_gruppi(forza=True)
                        await self.push()
                    return
            except aiohttp.ClientResponseError as exc:
                if exc.status != 404:
                    LOG.debug("Match details: %s", short_error(exc))
                    return
            except Exception as exc:
                LOG.debug("Match details: %s", short_error(exc))
                return

    async def _read_presence_once(self) -> str:
        data = await self.riot.local_get("/chat/v4/presences")
        presenze = {p["puuid"]: p for p in data.get("presences", [])
                    if p.get("puuid") and str(p.get("product", "")).lower() == "valorant"}
        mia = presenze.pop(self.riot.puuid, None)
        if mia is None:
            return "assente"
        data = self._decode_presence(mia.get("private") or "")
        changed = self._apply_presence(data)
        pid, size = self._party_info(data)
        if pid and size != 1:
            confermati = set()
            for uid, presenza in presenze.items():
                dati = self._decode_presence(presenza.get("private") or "")
                altro, _ = self._party_info(dati)
                if altro == pid:
                    confermati.add(uid)
                elif altro:
                    self._compagni.discard(uid)
            candidati = self._compagni | confermati
            if size and len(candidati) > size - 1:
                candidati = confermati if len(confermati) <= size - 1 else set()
            self._compagni = candidati
        if self._aggiorna_gruppi() or changed:
            await self.push()
        return "ok"

    async def current_match_id(self, max_age: float = 3.0) -> tuple[str, str]:
        if time.time() - self._match_at < max_age:
            return self._match_loop, self._match_id

        puuid = self.riot.puuid
        loop, match_id = "MENUS", ""
        core = await self.riot.remote_get(
            f"{self.riot.glz}/core-game/v1/players/{puuid}")
        if core:
            loop, match_id = "INGAME", core.get("MatchID", "")
        else:
            pre = await self.riot.remote_get(
                f"{self.riot.glz}/pregame/v1/players/{puuid}")
            if pre:
                loop, match_id = "PREGAME", pre.get("MatchID", "")

        self._match_loop, self._match_id = loop, match_id
        self._match_at = time.time()
        return loop, match_id

    async def detect_state_remote(self) -> None:
        self._glz_at = time.time()
        try:
            loop, match_id = await self.current_match_id()
        except Exception as exc:
            LOG.debug("Fallback stato non riuscito: %s", short_error(exc))
            return

        if loop == self._last_loop_state and match_id == self._last_match_id:
            return

        partita_nuova = bool(match_id) and match_id != self._last_match_id
        if loop != self._last_loop_state:
            LOG.info("Stato partita: %s -> %s (da core-game/pregame)",
                     self._last_loop_state or "?", loop)
        if partita_nuova:
            LOG.info("Partita nuova: %s", match_id[:8])
            self.forget_roster()

        was = self._last_loop_state
        self._last_loop_state = loop
        self._last_match_id = match_id
        self.state.live = {
            "loopState": loop,
            "loopLabel": STATE_LABELS.get(loop, loop),
            "queue": "—",
            "map": "—",
            "partySize": None,
            "provisioning": "",
            "score": None,
            "roundsPlayed": None,
            "scoreUnavailable": loop == "INGAME",
        }
        if loop == "MENUS":
            self.forget_roster()
        await self.push()
        if loop == "MENUS" and was in ("INGAME", "PREGAME"):
            self.programma_fine_partita()


    def forget_roster(self) -> bool:
        had = bool(self.state.roster)
        self.state.roster = {}
        self._roster_match = ""
        self._tiers.clear()
        self._pstats.clear()
        self._peeked.clear()
        self._roster_loop = ""
        if self._peek_task and not self._peek_task.done():
            self._peek_task.cancel()
        self._peek_task = None
        return had

    async def tieni_la_lobby(self) -> None:
        stato = self._last_loop_state
        if stato not in ("INGAME", "PREGAME", "MENUS", "AWAY"):
            self._lobby_ko = 0
            return
        if time.time() - self._roster_at <= 5:
            return
        if stato in ("MENUS", "AWAY"):
            self._lobby_ko = 0
            with contextlib.suppress(Exception):
                await self.refresh_roster()
            return
        adesso = (self.state.roster or {}).get("loop")
        try:
            await self.refresh_roster(force=adesso != self._last_loop_state)
        except Exception as exc:
            self._lobby_ko += 1
            LOG.debug("Lobby non aggiornata: %s", short_error(exc))
        else:
            if (self.state.roster or {}).get("loop") == self._last_loop_state:
                self._lobby_ko = 0
                return
            self._lobby_ko += 1
        if self._lobby_ko == 3:
            LOG.warning("Lobby ferma su %s con stato %s, rileggo token e identità.",
                        (self.state.roster or {}).get("loop") or "-",
                        self._last_loop_state)
        if self._lobby_ko >= 3 and self._lobby_ko % 3 == 0:
            with contextlib.suppress(Exception):
                await self.resync_identity()
            with contextlib.suppress(Exception):
                await self.refresh_roster(force=True)

    def _aggiorna_gruppi(self, forza: bool = False) -> bool:
        roster = self.state.roster
        loop = roster.get("loop")
        if loop not in ("PREGAME", "INGAME"):
            return False
        alleati = roster["allies"]
        squadra = {p["puuid"] for p in alleati if p["puuid"]}
        compagni = squadra & self._compagni
        live = self.state.live
        if live.get("loopState") != loop:
            live = {}
        size = live.get("partySize")
        flow = roster.get("provisioning") or live.get("provisioning")
        matchmaking = flow == "Matchmaking"
        completa = (matchmaking and not roster.get("ffa") and len(squadra) == 5
                    and self.riot.puuid in squadra)
        if completa and size == 5:
            compagni = squadra - {self.riot.puuid}
        elif size and len(compagni) >= size:
            compagni = set()
        ranked = (completa and loop == "INGAME" and roster.get("queueId") == "competitive"
                  and len(compagni) == 4 and size in (None, 5))
        if (not forza and roster.get("rankedFullStack") == ranked
                and all(p.get("party") == (p["puuid"] in compagni) for p in alleati)):
            return False

        roster["rankedFullStack"] = ranked
        players = alleati + roster["enemies"]
        for p in players:
            p["party"] = p["ally"] and p["puuid"] in compagni
            p.pop("pastGroup", None)
        if loop == "INGAME" and not roster.get("ffa") and not ranked:
            self.gruppi_probabili(players, roster["matchId"])
        alleati.sort(key=lambda p: (not p["me"], not p["party"], -(p["tier"] or 0), p["agent"]))
        return True

    async def refresh_roster(self, force: bool = False) -> None:
        self._roster_at = time.time()
        if force:
            self._match_at = 0.0
        try:
            loop, match_id = await self.current_match_id()
        except Exception as exc:
            LOG.debug("Roster: stato non leggibile (%s)", short_error(exc))
            return

        if loop == "MENUS" or not match_id:
            if await self.mostra_party():
                return
            self._party_id = ""
            if self.forget_roster():
                await self.push()
            return
        self._party_id = ""
        if (not force and loop == "INGAME" and match_id == self._roster_match
                and self._roster_loop == "INGAME"):
            if self._aggiorna_gruppi():
                await self.push()
            self._avvia_medie([p["puuid"]
                               for lato in ("allies", "enemies")
                               for p in self.state.roster.get(lato, [])])
            return

        if self._roster_match and match_id != self._roster_match:
            LOG.info("Partita cambiata (%s -> %s), lobby azzerata",
                     self._roster_match[:8], match_id[:8])
            if self.forget_roster():
                await self.push()

        try:
            found = (await self._pregame_roster(match_id) if loop == "PREGAME"
                     else await self._coregame_roster(match_id))
        except Exception as exc:
            LOG.debug("Roster non leggibile: %s", short_error(exc))
            return
        if not found:
            return
        players, meta = found
        if loop == "INGAME" and not meta.get("ffa"):
            self._party_match = match_id
        with contextlib.suppress(Exception):
            self.ricorda_lobby(match_id, players, meta)

        if match_id != self._roster_match:
            self._tiers.clear()
            self._pstats.clear()
            if self._peek_task and not self._peek_task.done():
                self._peek_task.cancel()
            self._peek_task = None
        await self._decorate(players, match_id)

        allies = [p for p in players if p["ally"]]
        enemies = [p for p in players if not p["ally"]]
        self.state.roster = {
            "matchId": match_id,
            "loop": loop,
            "allies": allies,
            "enemies": sorted(enemies, key=lambda p: (-(p["tier"] or 0), p["agent"])),
            **meta,
        }
        self._aggiorna_gruppi(forza=True)
        if (match_id, loop) != (self._roster_match, self._roster_loop):
            LOG.info("Roster partita %s (%s): %d in squadra, %d avversari",
                     match_id[:8], loop.lower(), len(allies), len(enemies))
        self._roster_match, self._roster_loop = match_id, loop

        for key in ("map", "queue"):
            if meta.get(key) and self.state.live.get(key) in (None, "", "—"):
                self.state.live[key] = meta[key]
        await self.push()
        self._avvia_medie([p["puuid"] for p in players])

    def _avvia_medie(self, puuids: list[str]) -> None:
        if self.peek == 0 or all(u in self._pstats for u in puuids):
            return
        if self._peek_task is None or self._peek_task.done():
            self._peek_task = asyncio.create_task(self._fill_stats(puuids))

    async def mostra_party(self) -> bool:
        pid = self._presence_party
        if not pid:
            self._compagni = set()
            return False
        try:
            party = await self.riot.remote_get(
                f"{self.riot.glz}/parties/v1/parties/{pid}")
        except Exception as exc:
            LOG.debug("Party non leggibile: %s", short_error(exc))
            return False
        if pid != self._presence_party:
            return False
        membri = (party or {}).get("Members") or []
        presenti = {m["Subject"] for m in membri if m.get("Subject")}
        if self.riot.puuid not in presenti:
            return False
        self._compagni = presenti - {self.riot.puuid}
        if len(membri) < 2:
            return False

        if pid != self._party_id:
            self._tiers.clear()
            self._pstats.clear()
            if self._peek_task and not self._peek_task.done():
                self._peek_task.cancel()
            self._peek_task = None

        con_capo = [(bool(m.get("IsOwner")), self._player_row(m, True, True))
                    for m in membri]
        players = [riga for _, riga in con_capo]
        await self._decorate(players)

        stato = str((party or {}).get("State") or "")
        coda = str(((party or {}).get("MatchmakingData") or {}).get("QueueID") or "")
        con_capo.sort(key=lambda x: (not x[0], not x[1]["me"],
                                     x[1]["name"] or "z"))
        self.state.roster = {
            "matchId": "",
            "loop": "PARTY",
            "party": True,
            "searching": stato.upper() == "MATCHMAKING",
            "queue": self.queue_label(coda),
            "queueId": coda,
            "map": "—",
            "ffa": False,
            "side": "",
            "enemiesHidden": False,
            "allies": [riga for _, riga in con_capo],
            "enemies": [],
        }
        if pid != self._party_id:
            LOG.info("Party di %d: %s", len(players),
                     ", ".join(p["name"] or "?" for p in players))
        self._party_id = pid
        self._roster_match, self._roster_loop = "", "PARTY"
        await self.push()
        self._avvia_medie([p["puuid"] for p in players])
        return True

    async def _coregame_roster(self, match_id: str):
        det = await self.riot.remote_get(
            f"{self.riot.glz}/core-game/v1/matches/{match_id}")
        if not det:
            return None
        rows = det.get("Players") or []
        my_team = next((p.get("TeamID") for p in rows
                        if p.get("Subject") == self.riot.puuid), "")
        players = [self._player_row(p, p.get("TeamID") == my_team, True)
                   for p in rows if not p.get("IsCoach")]
        queue = (det.get("MatchmakingData") or {}).get("QueueID") or ""
        flow = det.get("ProvisioningFlow") or ""
        squadra = "" if queue in FFA_QUEUES or flow == "ShootingRange" else my_team
        punteggio = (self.state.live or {}).get("score") or []
        giocati = sum(x for x in punteggio if isinstance(x, int)) if punteggio else None
        return players, {
            "map": self.map_label(det.get("MapID", "")),
            "queue": self.queue_label(queue, flow),
            "queueId": queue,
            "ffa": queue in FFA_QUEUES,
            "myTeam": squadra,
            "provisioning": flow,
            "side": side_label(squadra, giocati, queue),
            "server": server_label(det.get("GamePodID", "")),
            "enemiesHidden": False,
        }

    async def _pregame_roster(self, match_id: str):
        det = await self.riot.remote_get(
            f"{self.riot.glz}/pregame/v1/matches/{match_id}")
        if not det:
            return None
        rows = (det.get("AllyTeam") or {}).get("Players") or []
        players = [
            self._player_row(
                p, True,
                str(p.get("CharacterSelectionState", "")).lower() == "locked")
            for p in rows if not p.get("IsCoach")
        ]
        queue = det.get("QueueID") or ""
        ffa = queue in FFA_QUEUES
        return players, {
            "map": self.map_label(det.get("MapID", "")),
            "queue": self.queue_label(queue),
            "queueId": queue,
            "ffa": ffa,
            "provisioning": det.get("ProvisioningFlow"),
            "side": "" if ffa else side_label(
                (det.get("AllyTeam") or {}).get("TeamID", ""), None, queue),
            "server": server_label(det.get("GamePodID", "")),
            "enemiesHidden": not ffa,
        }


    def _player_row(self, p: dict[str, Any], ally: bool, locked: bool) -> dict[str, Any]:
        ident = p.get("PlayerIdentity") or {}
        puuid = p.get("Subject", "")
        return {
            "puuid": puuid,
            "me": puuid == self.riot.puuid,
            "ally": ally,
            "agent": self.agent_name(p.get("CharacterID", "")),
            "locked": locked,
            "incognito": bool(ident.get("Incognito")),
            "level": None if ident.get("HideAccountLevel") else ident.get("AccountLevel"),
            "name": "",
            "tier": None,
            "tierName": "—",
            "rr": None,
            "stale": False,
            "peakTier": None,
            "peakTierName": "—",
            "peakAct": "",
            "lastTier": None,
            "lastTierName": "—",
            "lastRR": None,
            "lastPlayed": None,
            "stats": None,
        }

    async def _decorate(self, players: list[dict[str, Any]],
                        escluso: str = "") -> None:
        with contextlib.suppress(Exception):
            await self._load_names([p["puuid"] for p in players])
        for p in players:
            p["name"] = ("" if p["incognito"] and not p["me"]
                         else self._names.get(p["puuid"], ""))

        missing = [p["puuid"] for p in players
                   if p["puuid"] and p["puuid"] not in self._tiers]
        if missing:
            await asyncio.gather(*(self._load_tier(u) for u in missing))
        for p in players:
            info = self._tiers.get(p["puuid"]) or {}
            tier = info.get("tier")
            p["tier"] = tier
            p["tierName"] = tier_name(tier) if tier is not None else "—"
            p["rr"] = info.get("rr")
            p["stale"] = bool(info) and not info.get("current", True)
            peak = info.get("peak")
            p["peakTier"] = peak
            p["peakTierName"] = tier_name(peak) if peak else "—"
            p["peakAct"] = info.get("peakAct", "")
            last = info.get("lastTier")
            p["lastTier"] = last
            p["lastTierName"] = tier_name(last) if last else "—"
            p["lastRR"] = info.get("lastRR")
            p["lastPlayed"] = info.get("lastPlayed")
            p["actGames"] = info.get("actGames")
            p["stats"] = self._pstats.get(p["puuid"]) if self.peek else {}
        self._segna_esiti()
        for p in players:
            p["met"] = None if p["me"] else self._visto_prima(p["puuid"], escluso)

    async def _load_names(self, puuids: list[str]) -> None:
        todo = sorted({u for u in puuids if u and u not in self._names})
        if not todo:
            return
        data = await self.riot.remote_put(
            f"{self.riot.pd}/name-service/v2/players", todo)
        for entry in data or []:
            name = entry.get("GameName") or ""
            tag = entry.get("TagLine") or ""
            if name:
                self._names[entry.get("Subject", "")] = f"{name}#{tag}" if tag else name


    async def _fill_stats(self, puuids: list[str]) -> None:
        todo = [u for u in puuids if u and u not in self._pstats]
        if not todo:
            return
        started = time.time()
        try:
            await asyncio.gather(*(self._load_stats(u) for u in todo))
        except asyncio.CancelledError:
            self._save_peek_cache()
            raise
        except Exception as exc:
            LOG.debug("Medie interrotte: %s", short_error(exc))
            return
        done = sum(1 for u in todo if self._pstats.get(u))
        games = sum((self._pstats.get(u) or {}).get("games", 0) for u in todo)
        LOG.info("Medie: %d/%d giocatori in %.0fs, %d partite, %d in cache, "
                 "%d 429 da Riot", done, len(todo),
                 time.time() - started, games, len(self._peeked), self._peek_429)
        self._save_peek_cache()

    async def _load_stats(self, puuid: str) -> None:
        stats: dict[str, Any] = {}
        if self.henrik.enabled:
            rows = await self.henrik.act_rows(
                puuid, self.riot.region, self._active_seasons)
            if rows is not None:
                self._pstats[puuid] = self._player_average(rows)
                await self._apply_stats()
                return
        try:
            if self.peek == PEEK_ACT:
                wanted = (self._tiers.get(puuid) or {}).get("actGames") or 0
                ids = await self.competitive_history(
                    puuid, limit=(wanted + 3) if wanted else 60)
            else:
                ids = await self.competitive_history(puuid, limit=self.peek)

            seen = await asyncio.gather(
                *(self._peek_match_details(i) for i in ids),
                return_exceptions=True)
            rows = [r[puuid] for r in seen
                    if isinstance(r, dict) and puuid in r
                    and (self.peek != PEEK_ACT
                         or r.get("_season") in self._active_seasons)]
            stats = self._player_average(rows)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.debug("Medie di %s non leggibili: %s", puuid[:8], short_error(exc))
        self._pstats[puuid] = stats
        self._save_peek_cache()
        await self._apply_stats()

    async def _peek_match_details(self, match_id: str) -> dict[str, dict[str, Any]]:
        if match_id in self._peeked:
            return self._peeked[match_id]
        async with self._peek_sem:
            if match_id in self._peeked:
                return self._peeked[match_id]
            det = None
            for attempt in range(4):
                now = time.time()
                if now < self._peek_cooldown:
                    await asyncio.sleep(self._peek_cooldown - now)
                try:
                    det = await self.riot.remote_get(
                        f"{self.riot.pd}/match-details/v1/matches/{match_id}")
                    break
                except asyncio.CancelledError:
                    raise
                except aiohttp.ClientResponseError as exc:
                    if exc.status != 429 or attempt == 3:
                        LOG.debug("Partita %s non letta: %s",
                                  match_id[:8], short_error(exc))
                        return {}
                    pause = attesa_429(exc, attempt + 1)
                    self._peek_cooldown = max(self._peek_cooldown, time.time() + pause)
                    self._peek_429 += 1
                except Exception as exc:
                    LOG.debug("Partita %s non letta: %s",
                              match_id[:8], short_error(exc))
                    return {}
            if det is None:
                return {}
            teams = {t.get("teamId"): t for t in (det or {}).get("teams", [])}
            info = (det or {}).get("matchInfo") or {}
            rows: dict[str, Any] = {
                "_season": str(info.get("seasonId", "")).lower(),
            }
            deciso = any(t.get("won") for t in teams.values())
            for p in (det or {}).get("players", []):
                st = p.get("stats") or {}
                team = teams.get(p.get("teamId")) or {}
                rows[p.get("subject", "")] = {
                    "kills": st.get("kills", 0),
                    "deaths": st.get("deaths", 0),
                    "assists": st.get("assists", 0),
                    "score": st.get("score", 0),
                    "rounds": st.get("roundsPlayed", 0),
                    "won": team.get("won") if deciso else None,
                }
            self._peeked[match_id] = rows
            return rows

    @staticmethod
    def _player_average(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows:
            return {}
        k = sum(r["kills"] for r in rows)
        d = sum(r["deaths"] for r in rows)
        a = sum(r["assists"] for r in rows)
        rounds = sum(r["rounds"] for r in rows)
        decided = [r for r in rows if r["won"] is not None]
        wins = sum(1 for r in decided if r["won"])
        shots = [r.get("shots") or {} for r in rows]
        head = sum(s.get("head", 0) for s in shots)
        aimed = head + sum(s.get("body", 0) + s.get("leg", 0) for s in shots)
        return {
            "games": len(rows),
            "hs": round(head / aimed * 100, 1) if aimed else None,
            "kda": round((k + a) / (d or 1), 2),
            "kd": round(k / (d or 1), 2),
            "acs": round(sum(r["score"] for r in rows) / rounds) if rounds else None,
            "winRate": round(wins / len(decided) * 100) if decided else None,
        }

    async def _apply_stats(self) -> None:
        touched = False
        for side in ("allies", "enemies"):
            for row in self.state.roster.get(side, []):
                fresh = self._pstats.get(row.get("puuid", ""))
                if fresh is not None and row.get("stats") != fresh:
                    row["stats"] = fresh
                    touched = True
        if touched:
            await self.push()

    async def _load_tier(self, puuid: str) -> None:
        info: dict[str, Any] = {}
        try:
            mmr = await self.riot.remote_get(
                f"{self.riot.pd}/mmr/v1/players/{puuid}")
            if mmr:
                info = self._read_mmr(mmr)
        except Exception as exc:
            LOG.debug("Rank di %s non leggibile: %s", puuid[:8], short_error(exc))
        self._tiers[puuid] = info

    def _read_mmr(self, mmr: dict[str, Any]) -> dict[str, Any]:
        comp = ((mmr.get("QueueSkills") or {}).get("competitive")) or {}
        seasons = comp.get("SeasonalInfoBySeasonID") or {}

        latest = mmr.get("LatestCompetitiveUpdate") or {}
        tier = latest.get("TierAfterUpdate")
        rr = latest.get("RankedRatingAfterUpdate")
        current = str(latest.get("SeasonID", "")).lower() in self._active_seasons

        if not tier:
            for sid, entry in seasons.items():
                if sid.lower() in self._active_seasons and entry.get("CompetitiveTier"):
                    tier = entry.get("CompetitiveTier")
                    rr = entry.get("RankedRating")
                    current = True
                    break

        migliore, peak_sid = (0, 0, ""), ""
        scorso: dict[str, Any] = {}
        for sid, entry in seasons.items():
            vittorie = entry.get("WinsByTier") or {}
            best = max([int(entry.get("CompetitiveTier") or 0)] + [int(k) for k in vittorie])
            chiave = (best, int(vittorie.get(str(best)) or 0),
                      self._act_start.get(sid.lower(), ""))
            if best and chiave > migliore:
                migliore, peak_sid = chiave, sid
            if sid.lower() == self._prev_act and entry.get("NumberOfGames"):
                scorso = entry
        peak = migliore[0]
        last = int(scorso.get("CompetitiveTier") or 0)

        act_games = sum(e.get("NumberOfGames", 0) for sid, e in seasons.items()
                        if sid.lower() in self._active_seasons
                        and sid.lower() in self._episodes)

        return {
            "tier": tier,
            "rr": rr,
            "current": current,
            "peak": peak or None,
            "peakAct": self.season_name(peak_sid) if peak_sid else "",
            "lastTier": last or None,
            "lastRR": scorso.get("RankedRating") if last else None,
            "lastPlayed": bool(scorso) if self._prev_act else None,
            "actGames": act_games,
        }


    def _ws_variants(self) -> list[dict[str, Any]]:
        assert self.riot.lock is not None
        lk = self.riot.lock
        scheme = "wss" if lk.protocol.lower() == "https" else "ws"
        hdr = {"Authorization": lk.basic_auth}
        base = f"{scheme}://127.0.0.1:{lk.port}"
        return [
            {"name": "wamp", "url": base + "/",
             "kw": {"headers": hdr, "protocols": ("wamp",)}},
            {"name": "plain", "url": base + "/",
             "kw": {"headers": hdr}},
            {"name": "wamp.2.json", "url": base + "/",
             "kw": {"headers": hdr, "protocols": ("wamp.2.json",)}},
            {"name": "no-slash", "url": base,
             "kw": {"headers": hdr}},
        ]

    async def probe_websocket(self) -> dict[str, Any] | None:
        for v in self._ws_variants():
            try:
                async with self.riot.session.ws_connect(
                    v["url"], ssl=self.riot._local_ssl, timeout=6, **v["kw"]
                ) as ws:
                    await ws.send_str('[5, "OnJsonApiEvent_chat_v4_presences"]')
                    LOG.info("Websocket: variante '%s' accettata", v["name"])
                    return v
            except aiohttp.WSServerHandshakeError as exc:
                LOG.debug("Websocket '%s' -> http %s", v["name"], exc.status)
            except Exception as exc:
                LOG.debug("Websocket '%s' -> %s", v["name"], exc)
        return None


    async def poll_presence(self, interval: float) -> None:
        misses = 0
        absent = 0
        seen_once = False

        async def go_idle(why: str, detail: str = "") -> None:
            if self.state.bridge != "waiting_game":
                if detail:
                    LOG.info("%s (%s). In attesa.", why, detail)
                else:
                    LOG.info("%s In attesa.", why)
                self.state.bridge = "waiting_game"
                self.state.error = self.state.error_en = None
                self._last_loop_state = ""
                self.state.live = {}
                self.forget_roster()
                await self.push()

        while True:
            try:
                result = await self._read_presence_once()
                misses = 0
                if result == "ok":
                    absent = 0
                    if self._presence_blind and time.time() - self._glz_at > 5:
                        await self.detect_state_remote()
                    await self.tieni_la_lobby()
                    if not seen_once:
                        seen_once = True
                        LOG.info("Presenza Valorant trovata.")
                    if self.state.bridge != "connected":
                        self.state.bridge = "connected"
                        await self.push()
                else:
                    absent += 1
                    if absent == 3:
                        await go_idle("Riot Client attivo, Valorant assente dalla presenza.")
            except Exception as exc:
                misses += 1
                absent = 0
                if misses == 3:
                    await go_idle("API locale non raggiungibile", short_error(exc))
                if misses >= 3 and misses % 5 == 0:
                    with contextlib.suppress(Exception):
                        if await self.resync_identity():
                            self.state.bridge = "connected"
                            self.state.error = None
                            await self.push()
                            await self.refresh_stats("cambio account")
                            misses = 0
            slow = misses >= 3 or absent >= 3
            await asyncio.sleep(5.0 if slow else interval)


    async def watch_ws(self, variant: dict[str, Any]) -> None:
        quiet = False
        while True:
            try:
                async with self.riot.session.ws_connect(
                    variant["url"], ssl=self.riot._local_ssl, heartbeat=30,
                    **variant["kw"]
                ) as ws:
                    await ws.send_str('[5, "OnJsonApiEvent_chat_v4_presences"]')
                    quiet = False
                    LOG.info("Websocket presenze attivo")
                    async for msg in ws:
                        if msg.type != aiohttp.WSMsgType.TEXT or not msg.data.strip():
                            continue
                        try:
                            frame = json.loads(msg.data)
                        except json.JSONDecodeError:
                            continue
                        if not (isinstance(frame, list) and len(frame) >= 3):
                            continue
                        payload = frame[2] or {}
                        for pr in (payload.get("data") or {}).get("presences", []):
                            if pr.get("puuid") != self.riot.puuid:
                                continue
                            if pr.get("product") != "valorant":
                                continue
                            self._apply_presence(self._decode_presence(pr.get("private") or ""))
                            self._aggiorna_gruppi()
                            await self.push()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if not quiet:
                    LOG.info("Websocket chiuso (%s), riprovo in background.", short_error(exc))
                    quiet = True
                await asyncio.sleep(5)

    async def watch_state(self) -> None:
        variant = await self.probe_websocket()
        if variant is None:
            LOG.warning("Websocket rifiutato dal client (build %s), uso polling "
                        "ogni 2s.", self.riot.client_version)
            await self.poll_presence(2.0)
        else:
            await asyncio.gather(
                self.watch_ws(variant),
                self.poll_presence(15.0),
            )

    async def watch_log(self) -> None:
        seen = None
        while True:
            await asyncio.sleep(2)
            ultima = LOG_LINES[-1] if LOG_LINES else None
            if ultima is not seen and self.clients:
                seen = ultima
                await self.push()

    async def periodic_refresh(self) -> None:
        while True:
            await asyncio.sleep(180)
            if self._last_loop_state in ("MENUS", "", "AWAY"):
                await self.refresh_stats(
                    "periodico", self.state.bridge == "waiting_game")
            elif self.henrik.enabled:
                await self.henrik.lifetime(self.riot.puuid, self.riot.region, size=1)
                await self.push()


class Discord:

    def __init__(self, tracker: Tracker) -> None:
        self.tracker = tracker
        self._fase = ""
        self._da = 0
        self._lettore: asyncio.StreamReader | None = None
        self._canale: asyncio.StreamWriter | None = None

    def attivita(self) -> dict[str, Any] | None:
        s = self.tracker.state
        live = s.live or {}
        fase = live.get("loopState") or ""
        if fase == "AWAY":
            fase = "MENUS"
        if s.bridge != "connected" or fase not in ("MENUS", "PREGAME", "INGAME"):
            self._fase = ""
            return None
        if fase != self._fase:
            self._fase, self._da = fase, int(time.time())
        if not s.discord:
            return None

        coda, mappa = (v if (v := live.get(k)) != "—" else ""
                       for k in ("queue", "map"))
        coda = (coda or "").replace(":", "")
        punti = live.get("score") or []
        if fase == "MENUS":
            titolo = (coda, "In Queue") if live.get("searching") else ("In Lobby",)
            mappa = ""
        elif fase == "PREGAME":
            titolo = (coda, "Agent Select")
        elif (all(isinstance(x, int) for x in punti) and len(punti) == 2
              and live.get("queueId") not in FFA_QUEUES
              and live.get("provisioning") != "ShootingRange"):
            titolo = (coda or "In Game", f"{punti[0]} - {punti[1]}")
        else:
            titolo = (coda or "In Game",)

        agente = ""
        if fase != "MENUS":
            agente = next((p["agent"] for p in (s.roster or {}).get("allies", [])
                           if p["me"] and p["locked"] and p["agent"] != "—"), "")
        size = live.get("partySize")
        gruppo = ("" if not size else "Solo" if size == 1
                  else f"Party {size}/5" if size <= 5 else f"Party {size}")

        tier = (s.rank or {}).get("tier") or 0
        rango = (RANK_ART.format(tier), tier_name(tier)) if tier > 2 else None
        arte = s.map_art.get(mappa or "", "").replace("listviewicon", "splash")
        immagini = [x for x in ((arte, mappa) if arte else None, rango) if x]
        figure = {}
        for chiave, (url, testo) in zip(("large", "small"), immagini):
            figure[f"{chiave}_image"], figure[f"{chiave}_text"] = url, testo

        primo = rango[1] if fase == "MENUS" and rango else agente
        fuori = {
            "details": ": ".join(x for x in titolo if x),
            "state": " | ".join(x for x in (primo, gruppo) if x),
            "timestamps": {"start": self._da},
            "assets": figure,
            "buttons": [{"label": "Get VALO-READOUT", "url": REPO_PAGE}],
        }
        return {k: v for k, v in fuori.items() if v}

    async def _manda(self, codice: int, corpo: dict[str, Any]) -> None:
        dati = json.dumps(corpo).encode()
        self._canale.write(struct.pack("<II", codice, len(dati)) + dati)
        await self._canale.drain()
        codice, lungo = struct.unpack("<II", await self._lettore.readexactly(8))
        risposta = json.loads(await self._lettore.readexactly(lungo))
        if codice == 2 or risposta.get("evt") == "ERROR":
            raise ConnectionError((risposta.get("data") or risposta).get("message"))

    async def _apri(self) -> None:
        loop = asyncio.get_running_loop()
        for n in range(10):
            lettore = asyncio.StreamReader()
            protocollo = asyncio.StreamReaderProtocol(lettore)
            try:
                canale, _ = await loop.create_pipe_connection(
                    lambda: protocollo, DISCORD_PIPE.format(n))
            except OSError:
                continue
            self._lettore = lettore
            self._canale = asyncio.StreamWriter(canale, protocollo, lettore, loop)
            await self._manda(0, {"v": 1, "client_id": DISCORD_APP})
            LOG.info("Discord collegato, stato attivo.")
            return
        raise ConnectionError("discord-ipc")

    def chiudi(self) -> None:
        if self._canale is not None:
            self._canale.close()
        self._canale = self._lettore = None

    async def _mostra(self, nuova: dict[str, Any] | None) -> None:
        if nuova is None:
            self.chiudi()
            return
        if self._canale is None:
            await self._apri()
        await self._manda(1, {
            "cmd": "SET_ACTIVITY", "nonce": str(time.time_ns()),
            "args": {"pid": os.getpid(), "activity": {
                **nuova, "created_at": int(time.time() * 1000)}},
        })

    async def segui(self) -> None:
        vista, quando = None, 0.0
        try:
            while True:
                try:
                    if self._lettore and (self._lettore.at_eof() or self._lettore.exception()):
                        self.chiudi()
                        vista = None
                    nuova = self.attivita()
                    if nuova != vista or (nuova and time.monotonic() - quando >= DISCORD_OGNI):
                        await asyncio.wait_for(self._mostra(nuova), 10)
                        vista, quando = nuova, time.monotonic()
                except Exception as exc:
                    LOG.debug("Discord: %s", short_error(exc))
                    self.chiudi()
                    vista = None
                await asyncio.sleep(5)
        finally:
            self.chiudi()


def mock_state() -> State:
    agents = ["Jett", "Reyna", "Omen", "Sova", "Killjoy", "Chamber"]
    maps = ["Ascent", "Haven", "Lotus", "Split", "Sunset", "Abyss"]
    rows = []
    rng = random.Random(7)
    for i in range(10):
        k, d, a = rng.randint(9, 27), rng.randint(8, 21), rng.randint(2, 9)
        won = rng.random() > 0.45
        rows.append({
            "matchId": f"mock-{i}",
            "map": rng.choice(maps),
            "agent": rng.choice(agents),
            "kills": k, "deaths": d, "assists": a,
            "acs": round(rng.uniform(160, 310), 1),
            "rounds": rng.randint(16, 25),
            "shots": {"head": rng.randint(20, 45),
                      "body": rng.randint(70, 130),
                      "leg": rng.randint(3, 14)},
            "won": won,
            "score": [13, rng.randint(4, 11)] if won else [rng.randint(4, 11), 13],
            "startedAt": int((time.time() - i * 5400) * 1000),
            "rrDelta": rng.randint(12, 26) if won else -rng.randint(10, 22),
        })
    s = State(bridge="connected", mock=True, discord=True if DISCORD_APP else None)
    s.account = {"name": "Sample", "tag": "EUW", "region": "eu"}
    s.live = {
        "loopState": "INGAME", "loopLabel": "In partita", "queue": "Competitive",
        "map": "Ascent", "partySize": 2, "provisioning": "Matchmaking",
        "score": [8, 5], "roundsPlayed": 13,
    }
    def mock_player(name, agent, ally, tier, me=False, rr=None):
        peak = min(tier + rng.randint(0, 4), 27)
        return {
            "puuid": f"mock-{name}", "me": me, "ally": ally, "agent": agent,
            "locked": True, "incognito": False, "level": rng.randint(40, 380),
            "name": name, "tier": tier, "tierName": tier_name(tier),
            "rr": rng.randint(0, 99) if rr is None else rr, "stale": False,
            "peakTier": peak, "peakTierName": tier_name(peak),
            "lastTier": max(tier - 1, 3), "lastTierName": tier_name(max(tier - 1, 3)),
            "lastRR": rng.randint(0, 99), "lastPlayed": True,
            "actGames": rng.randint(0, 180),
            "met": rng.choice([None, None, None, {
                "list": [
                    {"at": int(time.time() * 1000) - 3 * 86400000,
                     "map": "Ascent", "ally": True, "won": True},
                ],
                "times": 1, "ally": 1, "enemy": 0, "won": 1, "lost": 0,
                "lastAt": int(time.time() * 1000) - 3 * 86400000,
                "lastMap": "Ascent", "lastAlly": True, "lastWon": True,
            }, {
                "list": [
                    {"at": int(time.time() * 1000) - 40 * 86400000,
                     "map": "Split", "ally": False, "won": False},
                    {"at": int(time.time() * 1000) - 52 * 86400000,
                     "map": "Haven", "ally": False, "won": False},
                    {"at": int(time.time() * 1000) - 61 * 86400000,
                     "map": "Bind", "ally": True, "won": True},
                    {"at": int(time.time() * 1000) - 70 * 86400000,
                     "map": "Icebox", "ally": False, "won": False},
                ],
                "times": 4, "ally": 1, "enemy": 3, "won": 1, "lost": 3,
                "lastAt": int(time.time() * 1000) - 40 * 86400000,
                "lastMap": "Split", "lastAlly": False, "lastWon": False,
            }, {
                "list": [
                    {"at": int(time.time() * 1000) - 86400000,
                     "map": "Lotus", "ally": False, "won": None},
                    {"at": int(time.time() * 1000) - 9 * 86400000,
                     "map": "Sunset", "ally": False, "won": True},
                ],
                "times": 2, "ally": 0, "enemy": 2, "won": 1, "lost": 1,
                "lastAt": int(time.time() * 1000) - 86400000,
                "lastMap": "Lotus", "lastAlly": False, "lastWon": None,
            }]),
            "peakAct": rng.choice(["V26 // ACT II", "V25 // ACT VI",
                                   "EPISODE 9 // ACT III"]),
            "stats": {
                "games": 3,
                "kda": round(rng.uniform(0.8, 2.1), 2),
                "kd": round(rng.uniform(0.7, 1.6), 2),
                "acs": rng.randint(150, 320),
                "hs": round(rng.uniform(15, 38), 1),
                "winRate": rng.choice([0, 33, 50, 67, 100]),
            },
        }

    s.roster = {
        "matchId": "mock-live", "loop": "INGAME",
        "map": "Ascent", "queue": "Competitive", "queueId": "competitive",
        "ffa": False, "enemiesHidden": False, "side": "attacco",
        "server": "Frankfurt",
        "allies": [
            mock_player("Sample#EUW", "Jett", True, 27, me=True, rr=431),
            mock_player("Vetta#IT1", "Omen", True, 24),
            mock_player("Corvo#900", "Killjoy", True, 19),
            mock_player("Nadir#EUW", "Sova", True, 18),
            mock_player("Brina#TAG", "Sage", True, 17),
        ],
        "enemies": [
            mock_player("Aster#EUW", "Raze", False, 25),
            mock_player("Kobal#77", "Viper", False, 19),
            mock_player("Sirio#IT2", "Chamber", False, 19),
            mock_player("Talpa#EUW", "Skye", False, 18),
            mock_player("Zenit#123", "Cypher", False, 16),
        ],
    }
    s.roster["allies"][1]["party"] = True
    s.rank = {
        "tier": 27, "tierName": "Radiant", "rr": 431,
        "peakTier": 27, "peakTierName": "Radiant", "peakSeason": "Episode 7 // Act 3",
        "actWins": 34, "actGames": 61, "maxTier": 27,
    }
    s.tier_icons = TIER_DIR.is_dir() and any(TIER_DIR.glob("*.png"))
    s.matches = rows
    s.recent = Tracker._aggregate(rows)
    s.updated_at = time.time()
    return s


LOOPBACK = ("127.0.0.1", "localhost", "[::1]", "::1")


def nomi_locali(request: web.Request, schema: str = "") -> set[str]:
    sock = request.transport.get_extra_info("sockname") if request.transport else None
    porta = sock[1] if sock else None
    if porta is None:
        return set()
    nomi = {f"{schema}{h}:{porta}" for h in LOOPBACK}
    if porta == 80:
        nomi.update(f"{schema}{h}" for h in LOOPBACK)
    return nomi


def origin_allowed(request: web.Request) -> bool:
    origin = request.headers.get("Origin")
    return not origin or origin.lower() in nomi_locali(request, "http://")


def host_allowed(request: web.Request) -> bool:
    return (request.headers.get("Host") or "").lower() in nomi_locali(request)


def build_app(tracker: Tracker,
              stop: asyncio.Event | None = None) -> web.Application:
    app = web.Application()

    @web.middleware
    async def solo_da_qui(request: web.Request, handler):
        if not host_allowed(request):
            LOG.warning("Richiesta bloccata, host %s",
                        (request.headers.get("Host") or "")[:60])
            return web.json_response({"ok": False, "why": "host non ammesso"},
                                     status=403)
        if request.path in ("/ws", "/api/quit", "/api/henrik-key",
                            "/api/refresh", "/api/discord",
                            "/api/update") and not origin_allowed(request):
            LOG.warning("Richiesta a %s bloccata, origine %s",
                        request.path, request.headers.get("Origin"))
            return web.json_response({"ok": False, "why": "origine non ammessa"},
                                     status=403)
        return await handler(request)

    app.middlewares.append(solo_da_qui)

    async def intestazioni(_: web.Request, risposta: web.StreamResponse) -> None:
        risposta.headers["X-Frame-Options"] = "DENY"
        risposta.headers["X-Content-Type-Options"] = "nosniff"

    app.on_response_prepare.append(intestazioni)

    async def index(_: web.Request) -> web.StreamResponse:
        page = find_index()
        if page is None:
            return web.Response(
                text=MISSING_PAGE.format(a=WEB_DIR / "index.html", b=HERE / "index.html"),
                content_type="text/html",
                status=503,
            )
        resp = web.FileResponse(page)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    async def api_state(_: web.Request) -> web.StreamResponse:
        return web.json_response(tracker.state.to_json())

    async def api_refresh(_: web.Request) -> web.StreamResponse:
        asyncio.create_task(tracker.refresh_stats("richiesta manuale"))
        return web.json_response({"ok": True})

    async def ws_handler(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=25)
        await ws.prepare(request)
        tracker.clients[ws] = request.transport
        LOG.info("Dashboard collegato (%d attivi)", len(tracker.clients))
        try:
            await ws.send_str(json.dumps(tracker.state.to_json()))
            if tracker.state.error:
                asyncio.create_task(tracker.refresh_stats("riprovo dopo un errore"))
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT and msg.data == "refresh":
                    asyncio.create_task(tracker.refresh_stats("dal dashboard"))
        finally:
            tracker.clients.pop(ws, None)
            LOG.info("Dashboard scollegato (%d attivi)", len(tracker.clients))
        return ws

    async def api_henrik_key(request: web.Request) -> web.StreamResponse:
        with contextlib.suppress(Exception):
            body = await request.json()
            why = await tracker.henrik.adopt(
                str(body.get("key") or ""), tracker.riot.region, tracker.riot.puuid)
            if why in ("", "nuovo"):
                tracker.state.henrik = True
                tracker.state.henrik_key = tracker.henrik.key
                asyncio.create_task(tracker.refresh_stats("chiave nuova"))
                return web.json_response({"ok": True, "note": why})
            return web.json_response({"ok": False, "why": why,
                                      "whyEn": tr_en(why)}, status=400)
        return web.json_response({"ok": False, "why": "richiesta illeggibile",
                                  "whyEn": "unreadable request"}, status=400)

    async def api_discord(_: web.Request) -> web.StreamResponse:
        if tracker.state.discord is None:
            return web.json_response({"ok": False}, status=400)
        tracker.state.discord = not tracker.state.discord
        with contextlib.suppress(OSError):
            if tracker.state.discord:
                DISCORD_OFF.unlink(missing_ok=True)
            else:
                DISCORD_OFF.parent.mkdir(parents=True, exist_ok=True)
                DISCORD_OFF.touch()
        await tracker.push()
        return web.json_response({"ok": True})

    async def api_update(_: web.Request) -> web.StreamResponse:
        info = tracker.state.update or {}
        if info.get("state") in ("scarico", "installo", "riavvio"):
            return web.json_response({"ok": False, "why": "gia in corso"}, status=409)
        if not info.get("canInstall"):
            return web.json_response({"ok": False, "why": "non installabile"},
                                     status=400)
        asyncio.create_task(tracker.installa_aggiornamento(stop))
        return web.json_response({"ok": True})

    async def api_quit(_: web.Request) -> web.StreamResponse:
        LOG.info("Chiusura richiesta dal dashboard.")
        if stop is not None:
            asyncio.get_running_loop().call_later(0.3, stop.set)
        return web.json_response({"ok": True})

    app.router.add_post("/api/quit", api_quit)
    app.router.add_post("/api/update", api_update)
    app.router.add_post("/api/discord", api_discord)
    app.router.add_post("/api/henrik-key", api_henrik_key)
    app.router.add_get("/", index)
    app.router.add_get("/api/state", api_state)
    app.router.add_post("/api/refresh", api_refresh)
    app.router.add_get("/ws", ws_handler)
    if WEB_DIR.is_dir():
        app.router.add_static("/static", WEB_DIR)
    with contextlib.suppress(OSError):
        TIER_DIR.mkdir(parents=True, exist_ok=True)
    if TIER_DIR.is_dir():
        app.router.add_static("/tier", TIER_DIR)
    return app


async def is_our_bridge(session: aiohttp.ClientSession, url: str) -> bool:
    with contextlib.suppress(Exception):
        async with session.get(f"{url}/api/state", timeout=
                               aiohttp.ClientTimeout(total=2)) as r:
            return "bridge" in (await r.json(content_type=None))
    return False


def write_instance_lock(port: int) -> None:
    with contextlib.suppress(Exception):
        INSTANCE_LOCK.parent.mkdir(parents=True, exist_ok=True)
        INSTANCE_LOCK.write_text(json.dumps({"port": port, "pid": os.getpid()}),
                                 encoding="utf-8")


def clear_instance_lock(port: int) -> None:
    with contextlib.suppress(Exception):
        dati = json.loads(INSTANCE_LOCK.read_text(encoding="utf-8"))
        if dati.get("pid") == os.getpid() and dati.get("port") == port:
            INSTANCE_LOCK.unlink()


async def running_instance(session: aiohttp.ClientSession) -> str:
    with contextlib.suppress(Exception):
        dati = json.loads(INSTANCE_LOCK.read_text(encoding="utf-8"))
        porta = int(dati.get("port") or 0)
        if porta:
            url = f"http://127.0.0.1:{porta}"
            if await is_our_bridge(session, url):
                return url
    return ""


def already_open(url: str, open_browser: bool) -> BridgeError:
    if open_browser:
        with contextlib.suppress(Exception):
            webbrowser.open(url)
    return BridgeError(f"Tracker già attivo su {url}.",
                       f"Tracker already running on {url}.")


def ignora_reset(loop: asyncio.AbstractEventLoop,
                 contesto: dict[str, Any]) -> None:
    if isinstance(contesto.get("exception"), ConnectionResetError):
        return
    loop.default_exception_handler(contesto)


async def run(port: int, mock: bool, history: int, open_browser: bool,
              peek: int = PEEK_ACT) -> None:
    asyncio.get_running_loop().set_exception_handler(ignora_reset)
    timeout = aiohttp.ClientTimeout(total=30)
    connector = aiohttp.TCPConnector(ssl=remote_ssl())
    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        riot = RiotClient(session)
        tracker = Tracker(riot, history_size=history, peek=peek)
        tracker.porta = port

        if mock:
            tracker.state = mock_state()

        url = f"http://127.0.0.1:{port}"

        acceso = await running_instance(session)
        if acceso:
            raise already_open(acceso, open_browser)

        stop = asyncio.Event()
        app = build_app(tracker, stop)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        try:
            await web.TCPSite(runner, "127.0.0.1", port).start()
        except OSError as exc:
            await runner.cleanup()
            if await is_our_bridge(session, url):
                raise already_open(url, open_browser) from exc
            raise BridgeError(f"Porta {port} occupata. Avvia con --port 7891.",
                              f"Port {port} in use. Start with --port 7891.") from exc

        write_instance_lock(port)

        found = index_ui_version()
        if found is None:
            print("\n  ATTENZIONE: index.html non trovato.")
            print(f"  Mettilo in {WEB_DIR / 'index.html'}")
            print(f"  oppure accanto a bridge.py in {HERE / 'index.html'}")
        elif found != UI_VERSION:
            print()
            print("  " + "=" * 66)
            print(f"  ATTENZIONE: index.html e' della versione '{found}', questo")
            print(f"  bridge.py vuole la '{UI_VERSION}'. Hai aggiornato un file solo.")
            print(f"  Sostituisci {find_index()}")
            print("  " + "=" * 66)
        print(f"\n  valo-readout attivo su {url}")
        print("  Ctrl+C per fermare\n")
        if open_browser:
            with contextlib.suppress(Exception):
                webbrowser.open(url)

        tasks: list[asyncio.Task[Any]] = []

        async def boot() -> None:
            first = True
            while True:
                try:
                    await riot.connect()
                    tracker.state.account = {
                        "name": riot.game_name,
                        "tag": riot.game_tag,
                        "region": riot.region,
                    }
                    tracker.state.bridge = "connected"
                    tracker.state.error = None
                    await tracker.load_content()
                    tracker.load_row_cache()
                    tracker.load_peek_cache()
                    await tracker.refresh_stats("avvio")
                    tasks.append(asyncio.create_task(tracker.watch_state()))
                    tasks.append(asyncio.create_task(tracker.periodic_refresh()))
                    tasks.append(asyncio.create_task(tracker.watch_log()))
                    return
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    message = (str(exc) if isinstance(exc, BridgeError)
                               else f"Errore inatteso in avvio: {short_error(exc)}")
                    message_en = (exc.en if isinstance(exc, BridgeError)
                                  else f"Unexpected error at startup: {short_error(exc)}")
                    if first:
                        await tracker.fail(message, message_en)
                        first = False
                    else:
                        LOG.debug("Aggancio non riuscito: %s", short_error(exc))
                await asyncio.sleep(10)

        tasks.append(asyncio.create_task(tracker.cerca_aggiornamento()))

        if not mock:
            tasks.append(asyncio.create_task(boot()))
            if DISCORD_APP:
                tasks.append(asyncio.create_task(Discord(tracker).segui()))

        try:
            await stop.wait()
        finally:
            for t in tasks:
                t.cancel()
            for trasporto in list(tracker.clients.values()):
                if trasporto is not None:
                    trasporto.abort()
            await runner.cleanup()
            clear_instance_lock(port)
            if tracker.rilancia:
                with contextlib.suppress(OSError):
                    subprocess.Popen(
                        tracker.rilancia,
                        cwd=str(Path(tracker.rilancia[0]).parent),
                        env=ambiente_pulito(), close_fds=True,
                        creationflags=0x00000008 | 0x08000000)


async def diagnose() -> None:
    print()
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15),
                                     connector=aiohttp.TCPConnector(ssl=remote_ssl())) as sess:
        riot = RiotClient(sess)
        try:
            riot.lock = Lockfile.read()
            print(f"  lockfile      OK   porta {riot.lock.port}, pid {riot.lock.pid}")
        except BridgeError as exc:
            print(f"  lockfile      NO   {exc}")
            return

        for path in ("/entitlements/v1/token", "/chat/v1/session",
                     "/chat/v4/presences", "/riotclient/region-locale", "/help"):
            try:
                data = await riot.local_get(path)
                extra = ""
                if path == "/chat/v4/presences":
                    n = len((data or {}).get("presences", []))
                    extra = f"  ({n} presenze)"
                elif path == "/help":
                    ev = (data or {}).get("events", {})
                    extra = f"  ({len(ev)} eventi disponibili)"
                print(f"  GET {path:28} OK{extra}")
            except Exception as exc:
                print(f"  GET {path:28} NO   {exc}")

        try:
            await riot.refresh_tokens()
            await riot.load_identity()
            await riot.detect_region()
            await riot.detect_version()
            print(f"  identita      OK   {riot.game_name}#{riot.game_tag}")
            print(f"  regione       OK   {riot.region}/{riot.shard}  build {riot.client_version}")
        except Exception as exc:
            print(f"  identita      NO   {exc}")
            return

        tracker = Tracker(riot)

        print("\n  struttura della presenza:")
        try:
            data = await riot.local_get("/chat/v4/presences")
            entries = (data or {}).get("presences", [])
            print(f"    {len(entries)} presenze in lista")
            for i, pres in enumerate(entries):
                mine = pres.get("puuid") == riot.puuid
                print(f"    [{i}] product={pres.get('product')!r} "
                      f"tua={'SI' if mine else 'no'} chiavi={sorted(pres.keys())}")
                if not mine:
                    continue
                priv = pres.get("private") or ""
                print(f"         private: {len(priv)} caratteri")
                if not priv:
                    print("         vuoto: il client non espone piu' i dettagli qui")
                    continue
                try:
                    pad = "=" * (-len(priv) % 4)
                    blob = json.loads(base64.b64decode(priv + pad))
                except Exception as exc:
                    print(f"         non decodificabile ({exc})")
                    print(f"         inizio grezzo: {priv[:100]}")
                    continue
                print(f"         {len(blob)} campi decodificati:")
                for k in sorted(blob):
                    v = blob[k]
                    if isinstance(v, str):
                        if v == riot.puuid:
                            v = "<il tuo puuid>"
                        elif len(v) > 46:
                            v = v[:46] + "…"
                    print(f"           {k} = {v!r}")
        except Exception as exc:
            print(f"    NO   {short_error(exc)}")

        print("\n  stato dai miei endpoint (solo il mio puuid):")
        for label, url in (
            ("pregame", f"{riot.glz}/pregame/v1/players/{riot.puuid}"),
            ("core-game", f"{riot.glz}/core-game/v1/players/{riot.puuid}"),
        ):
            try:
                d = await riot.remote_get(url)
                print(f"    {label:22} {'in questo stato' if d else 'no (404)'}")
            except Exception as exc:
                print(f"    {label:22} errore: {short_error(exc)}")

        print("\n  handshake websocket, una variante per riga:")
        for v in tracker._ws_variants():
            try:
                async with sess.ws_connect(
                    v["url"], ssl=riot._local_ssl, timeout=6, **v["kw"]
                ) as ws:
                    await ws.send_str('[5, "OnJsonApiEvent_chat_v4_presences"]')
                    print(f"    {v['name']:22} ACCETTATA")
            except aiohttp.WSServerHandshakeError as exc:
                print(f"    {v['name']:22} rifiutata, http {exc.status}")
            except Exception as exc:
                print(f"    {v['name']:22} rifiutata, {type(exc).__name__}: {exc}")

        print("\n  endpoint remoti:")
        for label, url in (
            ("mmr", f"{riot.pd}/mmr/v1/players/{riot.puuid}"),
            ("match-history", f"{riot.pd}/match-history/v1/history/{riot.puuid}?startIndex=0&endIndex=1"),
            ("competitiveupdates", f"{riot.pd}/mmr/v1/players/{riot.puuid}/competitiveupdates?startIndex=0&endIndex=1&queue=competitive"),
        ):
            try:
                d = await riot.remote_get(url)
                print(f"    {label:22} OK{'' if d else '   (risposta vuota)'}")
                if label == "competitiveupdates" and (d or {}).get("Matches"):
                    print(f"      campi: {sorted((d['Matches'][0] or {}).keys())}")
            except Exception as exc:
                print(f"    {label:22} NO   {exc}")
    print()


def main() -> None:
    ap = argparse.ArgumentParser(description="Tracker Valorant locale")
    ap.add_argument("--port", type=int, default=7890)
    ap.add_argument("--mock", action="store_true", help="dati finti, gioco non richiesto")
    ap.add_argument("--history", type=int, default=10,
                    help="righe nella tabella storico (le medie usano tutto l'act)")
    ap.add_argument("--peek", default="act", metavar="N|act",
                    help="partite da leggere per ogni giocatore in lobby per "
                         "kda/acs/win rate: 'act' per tutto l'act in corso "
                         "(default), un numero per le ultime N, 0 per "
                         "disattivare")
    ap.add_argument("--no-browser", action="store_true", help="non aprire il browser")
    ap.add_argument("--diag", action="store_true",
                    help="prova ogni endpoint e stampa cosa risponde, poi esce")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    if sys.stdout is None or sys.stderr is None:
        with contextlib.suppress(OSError):
            STARTUP_LOG.parent.mkdir(parents=True, exist_ok=True)
            if STARTUP_LOG.exists() and STARTUP_LOG.stat().st_size > 1_000_000:
                STARTUP_LOG.unlink()
            stream = open(STARTUP_LOG, "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stderr = stream

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s  %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger().addHandler(UILogHandler())

    pulisci_in_sottofondo()

    if args.diag:
        asyncio.run(diagnose())
        return

    peek = PEEK_ACT if str(args.peek).strip().lower() == "act" else 0
    if peek != PEEK_ACT:
        try:
            peek = max(0, int(args.peek))
        except ValueError:
            sys.exit(f"--peek vuole un numero oppure 'act', non {args.peek!r}")

    try:
        asyncio.run(run(args.port, args.mock, args.history, not args.no_browser,
                        peek))
    except KeyboardInterrupt:
        print("\n  Chiuso.")
    except BridgeError as exc:
        print(f"\n  {exc}\n")
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()

