#!/usr/bin/env python3
"""Check every entry and write catalog/mods.json and catalog/textures.json.
native/<app>.json (an app's own block, see AGENTS.md) is checked against the entries and written into
catalog/mods.json as "native": {"<app>": ...}.
--fetch also opens every homepage, source and native link. FILE... checks only those files and writes
nothing."""
import argparse
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
KINDS = {"codes", "builtin", "settings", "riivolution"}
CATEGORIES = {"widescreen", "framerate", "fix", "graphics", "controls", "gameplay", "cheat",
              "translation", "mod"}
SETTINGS = {
    "Video_Settings": {"wideScreenHack", "SuggestedAspectRatio", "AspectRatio",
                       "SafeTextureCacheColorSamples"},
    "Video_Hacks": None,
    "Video_Enhancements": {"ForceTextureFiltering", "DisableCopyFilter",
                           "ArbitraryMipmapDetection"},
    "Core": {"CPUThread", "SyncGPU", "FPRF", "MMU", "Overclock", "OverclockEnable"},
}
SOURCES = {"github_release": ["repo", "tag", "asset_pattern"],
           "github_repo_path": ["repo", "ref", "path"], "gamebanana": ["mod"],
           "gdrive": ["file_id"], "gdrive_folder": ["folder_id", "file_pattern"],
           "mega": ["link"], "https": ["url"], "link": []}
COMMON = {"id": str, "name": str, "title": str, "game_ids": list, "author": str, "licence": str,
          "homepage": str, "notes": str}
OPTIONAL = {"revisions", "author_url", "updated", "verified", "recommended", "version"}
MOD = {"kind", "category", "aspect", "settings", "code_type", "lines", "code_name", "source", "xml",
       "riivolution_options", "size"}
TEX = {"source", "parts", "size", "sha256", "format", "layout", "textures", "downloads", "folder"}
HEX = re.compile(r"^[0-9A-Fa-f]{8} [0-9A-Fa-f]{8}$")
ONFRAME = re.compile(
    r"^0x[0-9A-Fa-f]{8}:(byte|word|dword):0x[0-9A-Fa-f]{1,8}(:0x[0-9A-Fa-f]{1,8})?$")
URL = re.compile(r"^https?://\S+$")
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# native/kartframe.json: KartFrame's Mods page (Mario Kart Wii packs it builds natively)
KF_PACK = {"id", "name", "game_id", "product", "status", "link", "link_label", "install", "layout",
           "editions"}
KF_LAYOUT = {"root", "keep", "code_pul", "riivolution", "online_only_code_writes"}
KF_EDITION = {"id", "name", "tooltip", "entry", "format", "size", "layout"}
KF_PATH = re.compile(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$")
KF_WRITE = re.compile(r"^0x([0-9A-Fa-f]{8})(\+([0-9]+))?$")


def check_source(source, bad):
    kind = source.get("type")
    if kind not in SOURCES:
        bad(f"source type {kind}")
        return
    for key in SOURCES[kind]:
        if key not in source:
            bad(f"source {kind} needs {key}")
    for key in ("url", "link"):
        if key in source and not source[key].startswith("https://"):
            bad(f"source {key} must be https")
    if ".." in str(source.get("path", "")):
        bad("source path")


def check(entry, textures, bad):
    for key, kind in COMMON.items():
        if not isinstance(entry.get(key), kind) or not entry[key]:
            bad(f"{key} is missing or not a {kind.__name__}")
            return
    for key in entry.keys() - COMMON.keys() - OPTIONAL - (TEX if textures else MOD):
        bad(f"unknown field {key}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", entry["id"]):
        bad("id must be [a-z0-9-]")
    for game in entry["game_ids"]:
        if not re.fullmatch(r"[A-Z0-9]{6}", game):
            bad(f"game ID {game}")
    if not URL.match(entry["homepage"]):
        bad("homepage is not an address")
    if entry.get("updated") and not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", entry["updated"]):
        bad("updated must be YYYY-MM or YYYY-MM-DD")
    if len(entry["notes"]) > 300:
        bad("notes are over 300 characters")
    if len(entry["name"]) > 48:
        bad("name is over 48 characters")

    linked = (entry.get("source") or {}).get("type") == "link"
    if textures:
        for source in entry.get("parts") or [entry.get("source") or {}]:
            check_source(source, bad)
        if not linked and entry.get("format") not in ("zip", "7z", "rar"):
            bad("format must be zip, 7z or rar")
        if entry.get("layout", "single") not in ("single", "variants"):
            bad("layout")
        if not linked and entry.get("textures") not in ("png", "dds"):
            bad("textures must be png or dds")
        return

    kind = entry.get("kind")
    if kind not in KINDS:
        bad(f"kind {kind}")
        return
    if entry.get("category") not in CATEGORIES:
        bad(f"category {entry.get('category')}")
    for setting in entry.get("settings", []):
        allowed = SETTINGS.get(setting.get("section"), set())
        if allowed is not None and setting.get("key") not in allowed:
            bad(f"setting {setting.get('section')}/{setting.get('key')} is not allowed")
        if not isinstance(setting.get("value"), str):
            bad("a setting's value must be a string")
    if kind == "settings" and not entry.get("settings"):
        bad("no settings")
    if kind in ("codes", "builtin") and entry.get("code_type") not in ("gecko", "ar", "onframe"):
        bad("code_type")
    if kind == "codes":
        lines = entry.get("lines") or []
        if not lines:
            bad("no lines")
        for line in lines:
            if not (ONFRAME if entry.get("code_type") == "onframe" else HEX).match(line):
                bad(f"code line {line!r}")
    if kind == "builtin" and not entry.get("code_name"):
        bad("no code_name")
    if kind == "riivolution":
        check_source(entry.get("source") or {}, bad)
        if not linked and not entry.get("xml"):
            bad("no xml")
        check_options(entry.get("riivolution_options", []), bad)
        if "size" in entry and (not isinstance(entry["size"], int) or entry["size"] <= 0):
            bad("size must be a number of bytes")
    elif "riivolution_options" in entry or "size" in entry:
        bad("riivolution_options and size are for kind riivolution")
    if entry.get("category") == "widescreen" and entry.get("aspect") != "16:9":
        bad("a widescreen entry needs aspect 16:9")
    if entry.get("category") == "widescreen" and entry["game_ids"][0][0] == "G":
        if not any(x.get("key") in ("SuggestedAspectRatio", "AspectRatio") and x["value"] == "1"
                   for x in entry.get("settings", [])):
            bad("a GameCube widescreen entry needs SuggestedAspectRatio 1")


def check_options(options, bad):
    for option in options:
        choice = option.get("choice") if isinstance(option, dict) else None
        if (not isinstance(option, dict) or set(option) != {"section", "option", "choice"}
                or not all(isinstance(option[k], str) and option[k] for k in ("section", "option"))
                or not isinstance(choice, int) or isinstance(choice, bool) or choice < 0):
            bad(f"riivolution option {option!r}")


def kf_path(value):
    return isinstance(value, str) and bool(KF_PATH.match(value)) and ".." not in value.split("/")


def check_kartframe(block, entries, bad):
    """native/kartframe.json. Every download comes from an entry: an edition names one with "entry" and
    takes its source, size, xml, riivolution_options and version (else updated). An edition without an
    entry is added from the player's own file and carries no address of any kind."""
    if set(block) != {"schema", "packs"} or block.get("schema") != 1:
        bad("kartframe: needs exactly schema 1 and packs")
        return
    ids = set()
    for pack in block["packs"]:
        pid = pack.get("id") if isinstance(pack, dict) else None
        name = f"kartframe {pid}"
        if not isinstance(pid, str) or not ID.match(pid) or len(pid) > 40 or pid == "base":
            bad(f"{name}: id must be [a-z0-9-], at most 40, not base")
            continue
        if pid in ids:
            bad(f"{name}: used twice")
        ids.add(pid)
        for key in pack.keys() - KF_PACK:
            bad(f"{name}: unknown field {key}")
        if not isinstance(pack.get("name"), str) or not 0 < len(pack["name"]) <= 48:
            bad(f"{name}: name is missing or over 48 characters")
        game = pack.get("game_id")
        if not isinstance(game, str) or not re.fullmatch(r"[A-Z0-9]{6}", game):
            bad(f"{name}: game_id")
        if pack.get("product", "pulsar") not in ("pulsar", "retro-rewind"):
            bad(f"{name}: product must be pulsar or retro-rewind")
        if pack.get("status") not in ("works", "testing"):
            bad(f"{name}: status must be works or testing")
        if "link" in pack and (not isinstance(pack["link"], str) or not pack["link"].startswith("https://")
                               or not URL.match(pack["link"])):
            bad(f"{name}: link must be an https address")
        if "link_label" in pack and ("link" not in pack or not isinstance(pack["link_label"], str)
                                     or not 0 < len(pack["link_label"]) <= 40):
            bad(f"{name}: link_label needs a link and at most 40 characters")
        if "install" in pack and (pack["install"] != {"type": "retro_rewind_feed"}
                                  or pack.get("product") != "retro-rewind"):
            bad(f"{name}: install can only be {{\"type\": \"retro_rewind_feed\"}}, for product retro-rewind")
        editions = pack.get("editions")
        if not isinstance(editions, list) or not editions:
            bad(f"{name}: no editions")
            continue
        edition_ids = set()
        for edition in editions:
            eid = edition.get("id") if isinstance(edition, dict) else None
            where = f"{name}/{eid}"
            if not isinstance(eid, str) or not ID.match(eid) or len(eid) > 40 or eid in edition_ids:
                bad(f"{where}: edition id must be [a-z0-9-], at most 40, unique in the pack")
                continue
            edition_ids.add(eid)
            for key in edition.keys() - KF_EDITION:
                bad(f"{where}: unknown field {key}")
            if not isinstance(edition.get("name"), str) or not 0 < len(edition["name"]) <= 32:
                bad(f"{where}: name is missing or over 32 characters")
            if "tooltip" in edition and (not isinstance(edition["tooltip"], str) or len(edition["tooltip"]) > 100):
                bad(f"{where}: tooltip over 100 characters")
            if edition.get("format", "riivolution") not in ("riivolution", "disc"):
                bad(f"{where}: format must be riivolution or disc")
            entry = None
            if "entry" in edition:
                entry = entries.get(edition["entry"])
                if entry is None:
                    bad(f"{where}: no entry {edition['entry']}")
                elif entry.get("kind") != "riivolution" or game not in entry.get("game_ids", []):
                    bad(f"{where}: entry {edition['entry']} is not a riivolution entry for {game}")
                if "size" in edition:
                    bad(f"{where}: the size comes from the entry")
                if edition.get("format", "riivolution") != "riivolution":
                    bad(f"{where}: an entry is a Riivolution download")
            elif "size" in edition and (not isinstance(edition["size"], int) or edition["size"] <= 0):
                bad(f"{where}: size must be a number of bytes")
            layout = dict(pack.get("layout") or {})
            layout.update(edition.get("layout") or {})
            for key in layout.keys() - KF_LAYOUT:
                bad(f"{where}: unknown layout field {key}")
            root = layout.get("root", ".")
            if root != "." and not kf_path(root):
                bad(f"{where}: layout root must be a relative path")
            if not kf_path(layout.get("code_pul")):
                bad(f"{where}: layout code_pul must be a relative path")
            keep = layout.get("keep", [])
            if not isinstance(keep, list) or not all(isinstance(k, str) and kf_path(k) and "/" not in k for k in keep):
                bad(f"{where}: layout keep must be a list of folder names")
            riiv = layout.get("riivolution", {})
            if riiv is not None:
                if not isinstance(riiv, dict) or riiv.keys() - {"xml", "options"}:
                    bad(f"{where}: layout riivolution must be null or {{xml, options}}")
                    riiv = {}
                if "xml" in riiv and not kf_path(riiv["xml"]):
                    bad(f"{where}: layout riivolution xml must be a relative path")
                check_options(riiv.get("options", []), lambda t: bad(f"{where}: {t}"))
                xml = riiv.get("xml") or (entry or {}).get("xml")
                if not xml:
                    bad(f"{where}: no Riivolution xml (set layout riivolution to null for none)")
                elif "xml" not in riiv and root != "." and not xml.startswith(root + "/"):
                    bad(f"{where}: the entry's xml is outside layout root; give layout riivolution xml")
            for write in layout.get("online_only_code_writes", []):
                m = KF_WRITE.match(write) if isinstance(write, str) else None
                start = int(m.group(1), 16) if m else 0
                length = int(m.group(3)) if m and m.group(3) else 4
                if not m or not 1 <= length <= 0x1000 or start < 0x80000000 or start + length > 0x81800000:
                    bad(f"{where}: online_only_code_writes {write!r} (0xADDRESS or 0xADDRESS+bytes)")


BV_PACK = {"id", "name", "install", "link", "link_label", "editions"}
BV_EDITION = {"id", "name", "tooltip", "entry", "format", "size"}


def check_botovr(block, entries, bad):
    """native/botovr.json: Boto VR's packs, the same packs and editions as KartFrame's block. An edition
    names a riivolution entry (its download, size, xml, options and version) or is the player's own
    disc image ("format": "disc", no entry). It carries no address of any kind."""
    if set(block) != {"schema", "packs"} or block.get("schema") != 1:
        bad("botovr: needs exactly schema 1 and packs")
        return
    ids, used = set(), set()
    for pack in block["packs"]:
        pid = pack.get("id") if isinstance(pack, dict) else None
        name = f"botovr {pid}"
        if not isinstance(pid, str) or not ID.match(pid) or len(pid) > 40:
            bad(f"{name}: id must be [a-z0-9-], at most 40")
            continue
        if pid in ids or pid in entries:
            bad(f"{name}: used twice (packs and entries share ids)")
        ids.add(pid)
        for key in pack.keys() - BV_PACK:
            bad(f"{name}: unknown field {key}")
        if not isinstance(pack.get("name"), str) or not 0 < len(pack["name"]) <= 48:
            bad(f"{name}: name is missing or over 48 characters")
        if "link" in pack and (not isinstance(pack["link"], str) or not pack["link"].startswith("https://")
                               or not URL.match(pack["link"])):
            bad(f"{name}: link must be an https address")
        if "link_label" in pack and ("link" not in pack or not isinstance(pack["link_label"], str)
                                     or not 0 < len(pack["link_label"]) <= 40):
            bad(f"{name}: link_label needs a link and at most 40 characters")
        if "install" in pack and pack["install"] != {"type": "retro_rewind_feed"}:
            bad(f"{name}: install can only be {{\"type\": \"retro_rewind_feed\"}}")
        editions = pack.get("editions")
        if not isinstance(editions, list) or not editions or not 0 < len(editions) <= 8:
            bad(f"{name}: one to eight editions")
            continue
        edition_ids, with_entry = set(), 0
        for edition in editions:
            eid = edition.get("id") if isinstance(edition, dict) else None
            where = f"{name}/{eid}"
            if not isinstance(eid, str) or not ID.match(eid) or len(eid) > 40 or eid in edition_ids:
                bad(f"{where}: edition id must be [a-z0-9-], at most 40, unique in the pack")
                continue
            edition_ids.add(eid)
            for key in edition.keys() - BV_EDITION:
                bad(f"{where}: unknown field {key}")
            if not isinstance(edition.get("name"), str) or not 0 < len(edition["name"]) <= 32:
                bad(f"{where}: name is missing or over 32 characters")
            if "tooltip" in edition and (not isinstance(edition["tooltip"], str) or len(edition["tooltip"]) > 100):
                bad(f"{where}: tooltip over 100 characters")
            fmt = edition.get("format", "riivolution")
            if fmt not in ("riivolution", "disc"):
                bad(f"{where}: format must be riivolution or disc")
            if "entry" in edition:
                with_entry += 1
                entry = entries.get(edition["entry"])
                if entry is None or entry.get("kind") != "riivolution":
                    bad(f"{where}: entry {edition['entry']} is not a riivolution entry")
                if edition["entry"] in used:
                    bad(f"{where}: entry {edition['entry']} is in another edition")
                used.add(edition["entry"])
                if "size" in edition or fmt != "riivolution":
                    bad(f"{where}: the size and the format come from the entry")
            elif fmt == "riivolution":
                bad(f"{where}: a riivolution edition names its entry")
            elif "size" in edition and (not isinstance(edition["size"], int) or edition["size"] <= 0):
                bad(f"{where}: size must be a number of bytes")
        if not with_entry:
            bad(f"{name}: at least one edition names an entry")
        if "install" in pack and (with_entry != 1 or len(editions) != 1):
            bad(f"{name}: a retro_rewind_feed pack has one edition, with an entry")


NATIVE = {"kartframe": check_kartframe, "botovr": check_botovr}


def address(source):
    kind = source.get("type")
    if kind == "github_release":
        return f"https://github.com/{source['repo']}/releases"
    if kind == "github_repo_path":
        return f"https://github.com/{source['repo']}"
    if kind == "gamebanana":
        return f"https://gamebanana.com/mods/{source['mod']}"
    if kind == "gdrive":
        return f"https://drive.google.com/file/d/{source['file_id']}/view"
    if kind == "gdrive_folder":
        return f"https://drive.google.com/drive/folders/{source['folder_id']}"
    if kind == "https":
        return source["url"]
    return None


def opens(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            reply.read(400)
            return reply.status, ""
    except Exception as error:  # every failure is reported the same way
        return getattr(error, "code", None), str(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()

    errors, ids, count = [], set(), 0
    out = {"mods": [], "textures": []}
    files = [pathlib.Path(f).resolve() for f in args.files]
    for path in files or sorted(ROOT.glob("entries/*/*.json")):
        try:
            entries = json.loads(path.read_text())
        except ValueError as error:
            errors.append(f"{path.name}: {error}")
            continue
        for entry in entries:
            count += 1
            name = entry.get("id", "?")
            check(entry, path.parent.name == "textures",
                  lambda text, name=name: errors.append(f"{name}: {text}"))
            if name in ids:
                errors.append(f"{name}: used twice")
            ids.add(name)
            out[path.parent.name].append(entry)
            if not args.fetch:
                continue
            urls = [entry.get("homepage")]
            urls += [address(s) for s in entry.get("parts") or [entry.get("source") or {}]]
            for url in filter(None, urls):
                status, why = opens(url)
                if status != 200:
                    errors.append(f"{name}: {url} answered {status} {why[:80]}")

    native = {}
    if not args.files:
        entries = {e.get("id"): e for e in out["mods"]}
        for path in sorted(ROOT.glob("native/*.json")):
            if path.stem not in NATIVE:
                errors.append(f"{path.name}: no check for this app")
                continue
            try:
                native[path.stem] = json.loads(path.read_text())
            except ValueError as error:
                errors.append(f"{path.name}: {error}")
                continue
            NATIVE[path.stem](native[path.stem], entries, errors.append)
            if args.fetch:
                for pack in native[path.stem].get("packs", []):
                    if isinstance(pack, dict) and pack.get("link"):
                        status, why = opens(pack["link"])
                        if status != 200:
                            errors.append(f"{path.name}: {pack['link']} answered {status} {why[:80]}")

    for error in errors:
        print("ERROR", error)
    print(f"{count} entries, {len(errors)} errors")
    if errors:
        sys.exit(1)
    if not args.files:
        for kind, key in (("mods", "mods"), ("textures", "packs")):
            catalog = {"schema": 1, key: out[kind]}
            if kind == "mods" and native:
                catalog["native"] = native
            (ROOT / "catalog" / f"{kind}.json").write_text(
                json.dumps(catalog, indent=1, ensure_ascii=False) + "\n")


main()
