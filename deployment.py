"""Resumable first-run data, MCP and LLM checks for the Windows launcher."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
from time import monotonic, sleep

import requests

import agent
from gis import DATA
from prepare_data import prepare_pcbs, snapshot

LOCAL = "http://127.0.0.1:11434"
STATE = agent.ROOT / ".palgeo-setup.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def say(message):
    print(message, flush=True)

def read_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def confirm(message, headless):
    if headless:
        return False
    try:
        return input(message + " [y/N] ").strip().casefold() in {"y", "yes"}
    except EOFError:
        return False

def prepare_data(state, headless, accept_official, retry):
    if not (DATA / "pcbs.csv").is_file():
        say("[Data] Rebuilding local PCBS indicators.")
        prepare_pcbs()
    target = DATA / "planning_index.json"
    if not target.exists():
        seed = json.loads((DATA / "planning_legend.json").read_text(encoding="utf-8-sig"))
        if not seed or not all({"text","page","url","municipality","plan"} <= row.keys() for row in seed):
            raise ValueError("The bundled planning legend is incomplete.")
        snapshot(target, seed)
        say("[Data] Rebuilt the contextual planning index from the reviewed legend.")
    else:
        json.loads(target.read_text(encoding="utf-8-sig"))
        say("[Data] Bundled PCBS and contextual planning index are ready.")
    missing = [name for name in ("landuse", "localities", "planned_roads") if not (DATA / f"{name}.geojson").is_file()]
    if not missing:
        say("[Data] Local GeoMOLG and UNDP snapshots are ready.")
        return
    if accept_official:
        state["official_data"] = "allow"
    elif (retry or "official_data" not in state) and not headless:
        say("[Data] GeoMOLG and UNDP shapes are available by public query for local educational analysis.")
        say("[Data] Redistribution rights and source vintage are unresolved. The ZIP excludes their geometry.")
        state["official_data"] = "allow" if confirm("Retrieve and cache those sources on this computer?", headless) else "decline"
    if state.get("official_data") != "allow":
        say("[Data] Official layers need consent. To enable the full planning analysis, double-click retry_setup.bat.")
        return
    import import_planning
    import import_localities
    import import_planned_roads
    commands = {
        "landuse": lambda: import_planning.import_landuse(
            import_planning.MAP,"Ramallah structural plan (service version undated)",
            "Public query for local educational analysis. Redistribution permission not established.","undated"),
        "localities": import_localities.main,
        "planned_roads": import_planned_roads.main,
    }
    for name in missing:
        say(f"[Data] Retrieving {name} from its official service.")
        try:
            commands[name]()
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, requests.RequestException) as exc:
            say(f"[Data] {name} unavailable: {exc}")
            say("[Data] The other features can run. Reopen run.bat to retry missing sources.")
        else:
            say(f"[Data] {name} validated and saved.")

def ollama_executable():
    candidates = (shutil.which("ollama"), Path(os.environ.get("LOCALAPPDATA","")) / "Programs" / "Ollama" / "ollama.exe",
                  Path(os.environ.get("ProgramFiles","")) / "Ollama" / "ollama.exe")
    return next((str(path) for path in candidates if path and Path(path).is_file()), None)

def local_tags():
    response = requests.get(LOCAL + "/api/tags", timeout=(1,3))
    response.raise_for_status()
    return response.json()["models"]

def verify_llm(state, headless, retry, owned_services):
    if agent.URL != LOCAL + "/v1":
        if not agent.health():
            raise RuntimeError("The configured LLM endpoint or model is unavailable. Check .env.")
        say("[LLM] Configured provider lists the selected model. The local installer is skipped.")
        return
    binary = ollama_executable()
    try:
        models = local_tags()
    except (requests.RequestException, ValueError, KeyError):
        if not binary:
            if not shutil.which("winget") or not confirm(
                "[LLM] Install official Ollama using Windows Package Manager?", headless
            ):
                raise RuntimeError("Ollama is unavailable. Install it from https://ollama.com/download/windows or reopen run.bat to retry.")
            code = subprocess.call(["winget","install","--id","Ollama.Ollama","--exact","--source","winget",
                                    "--scope","user","--accept-source-agreements","--accept-package-agreements"])
            binary = ollama_executable()
            if code or not binary:
                raise RuntimeError("Ollama setup did not complete. See the winget output and reopen run.bat.")
        # Leave a pre-existing service alone. Only stop the process we own.
        try:
            models = local_tags()
        except (requests.RequestException, ValueError, KeyError):
            say("[LLM] Starting the local Ollama service.")
            env = dict(os.environ, OLLAMA_HOST=LOCAL)
            service = subprocess.Popen([binary,"serve"],env=env,creationflags=NO_WINDOW)
            owned_services.append(service)
            deadline = monotonic() + 20
            while monotonic() < deadline:
                try:
                    models = local_tags()
                    break
                except (requests.RequestException, ValueError, KeyError):
                    if service.poll() is not None:
                        raise RuntimeError(f"Ollama exited with code {service.returncode}. Check port 11434 and restart run.bat.") from None
                    sleep(1)
            else:
                raise RuntimeError("Ollama did not become ready on the local port.") from None
    tag = next((row for row in models if row.get("name") == agent.MODEL or row.get("model") == agent.MODEL), None)
    if tag is None:
        if not binary:
            raise RuntimeError("Ollama is reachable, but its command-line installer was not located. Reopen run.bat after installing Ollama.")
        say(f"[LLM] Downloading {agent.MODEL} from Ollama. The default model requires about 2 GB.")
        try:
            code = subprocess.call([binary,"pull",agent.MODEL],
                                   env=dict(os.environ, OLLAMA_HOST=LOCAL),timeout=1800)
        except subprocess.TimeoutExpired:
            raise RuntimeError("Model download timed out. Reopen run.bat to resume the pull.") from None
        if code:
            raise RuntimeError(f"Ollama pull {agent.MODEL} failed. Check connection or disk space, then reopen run.bat.")
        tag = next((row for row in local_tags() if row.get("name") == agent.MODEL or row.get("model") == agent.MODEL), None)
        if tag is None:
            raise RuntimeError("Ollama did not list the downloaded model.")
    proof = {"model":agent.MODEL,"digest":tag.get("digest")}
    if retry or not proof["digest"] or state.get("inference") != proof:
        say(f"[LLM] Running a real {agent.MODEL} inference check.")
        response = requests.post(LOCAL + "/api/generate",timeout=(4,150),json={
            "model":agent.MODEL,"prompt":"What is two plus two? Reply with the digit 4 only.",
            "stream":False,"think":False,"options":{"temperature":0,"num_predict":20,"num_ctx":512}})
        response.raise_for_status()
        result = response.json()
        if not result.get("done") or not result.get("eval_count") or "4" not in result.get("response",""):
            raise RuntimeError("The local model did not pass its inference check. Re-double-click retry_setup.bat.")
        state["inference"] = proof
        say(f"[LLM] Real inference passed ({result['eval_count']} generated tokens).")
    else:
        say(f"[LLM] {agent.MODEL} is available and matches the previously tested digest.")

def prepare(headless, accept_official, retry, owned_services):
    state = read_state()
    try:
        prepare_data(state,headless,accept_official,retry)
        try:
            verify_llm(state,headless,retry,owned_services)
        except (OSError, ValueError, RuntimeError, KeyError, requests.RequestException) as exc:
            say(f"[LLM] {exc}")
            say("[LLM] Direct GIS tools remain available. Double-click retry_setup.bat for a fresh check.")
        say("[MCP] Starting and verifying the local, read-only MCP worker over stdio.")
        result = asyncio.run(agent.direct("list_layers",{}))
        if result.get("status") != "ok" or not result.get("rows"):
            raise RuntimeError("MCP responded without its layer catalogue.")
        say("[MCP] Tool discovery and layer catalogue invocation passed.")
    finally:
        snapshot(STATE,state)
