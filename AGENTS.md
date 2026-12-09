# AGENTS.md

Technical detail kept out of the README: how the repo is laid out and how a fix or an entry is added. The layout follows [3ds-game-fixes](https://github.com/simplysanatori/3ds-game-fixes) wherever the systems allow it.

## Layout

```
entries/mods/<game id>.json        mods, patches and cheats of one game (a list of entries)
entries/textures/<game id>.json    texture packs of one game (a list of entries)
native/<app>.json                  an app's own block over the entries (kartframe.json, botovr.json)
catalog/mods.json                  built from entries/ and native/ by tools/build.py; what an app reads
catalog/textures.json              the same for texture packs
games/<game>-<region>/             our own fixes: README.md, AGENTS.md, the code file, images/
docs/USER_GUIDE.md                 how codes, mods and texture packs are installed
tools/build.py                     checks every entry and writes catalog/
```

- Folder names are lowercase, with the region last.
- A game is named by its 6-character game ID (`GFEE01`). An entry file is named after its first one.
- Texture packs and other people's mods are never in this repo: they are downloaded from their authors.

## An entry (both lists)

| Field | |
|---|---|
| `id` | `[a-z0-9-]`, unique |
| `name` | what the list shows: short, title case, no game name |
| `title` | the game's name |
| `game_ids` | every 6-character game ID it works on |
| `revisions` | optional: the disc revisions it works on (`[0]`). Codes nearly always need it |
| `author`, `author_url` | as the source credits them |
| `licence` | as stated by the author, else `Not stated` |
| `homepage` | the page the entry came from |
| `updated` | `YYYY-MM` or `YYYY-MM-DD` |
| `notes` | one or two short sentences: what it does, what it needs |
| `verified` | true only when tested here: booted, with before/after pictures of the same scene. Default false |
| `recommended` | the maintainer's pick. Default false |

## mods.json: `kind`

- `codes`: `code_type` (`gecko`, `ar` or `onframe`) and `lines`, the code as Dolphin's game INIs have it. Optional `settings`.
- `builtin`: a code Dolphin ships in its own game INI: `code_type` and `code_name`, exactly as there, without the `$` and the `[author]`.
- `settings`: only `settings`.
- `riivolution`: `source` (below) and `xml`, the path pattern of the Riivolution XML inside the download. Optional `size` (bytes, for the progress bar and the free-space check) and `riivolution_options`.
  - `riivolution_options`: `[{"section": "...", "option": "...", "choice": 1}]`. Section and option are the names in the XML; `choice` is Riivolution's 1-based number, 0 is off. The app switches these on when it enables the mod. Packs whose XML has no `default=` need it, or nothing is patched. Open the XML and copy the names exactly.
  - Apps older than the field drop the entry (unknown field), so such entries do not show there.
  - An entry that points at a "latest" or versioned URL (Retro Rewind: `.../6.13.5-full.zip`) must be bumped at each release of the pack: check `https://update.rwfc.net/RetroRewind/RetroRewindInstall.txt`, then update `url`, `size` and `updated`.

`category`: `widescreen`, `framerate`, `fix`, `graphics`, `controls`, `gameplay`, `cheat`, `translation`, `mod`.

`aspect`: `16:9` for anything that makes the picture wide. A GameCube widescreen code also needs `{"section": "Video_Settings", "key": "SuggestedAspectRatio", "value": "1"}` in `settings` (Force 16:9), or the picture stays 4:3.

`settings`: `{"section", "key", "value"}`. Allowed: `Video_Settings` (`wideScreenHack`, `SuggestedAspectRatio`, `AspectRatio`, `SafeTextureCacheColorSamples`), `Video_Hacks` (any key), `Video_Enhancements` (`ForceTextureFiltering`, `DisableCopyFilter`, `ArbitraryMipmapDetection`), `Core` (`CPUThread`, `SyncGPU`, `FPRF`, `MMU`, `Overclock`, `OverclockEnable`).

## textures.json

`source` or `parts` (a list, joined in order), `size` (bytes), `sha256` (optional), `format` (`zip`, `7z`, `rar`), `layout`: `single` (the folder that holds the textures, wrapper folders are dropped) or `variants` (its folders are choices), `textures` (`png` or `dds`), `downloads` (optional count).

## `source`

```
{"type": "github_release", "repo": "owner/name", "tag": "latest", "asset_pattern": "Name-*.zip"}
{"type": "github_repo_path", "repo": "owner/name", "ref": "main", "path": "dir/"}
{"type": "gamebanana", "mod": 12345, "file_pattern": "*.zip"}
{"type": "gdrive", "file_id": "..."}
{"type": "gdrive_folder", "folder_id": "...", "file_pattern": "*.zip"}
{"type": "mega", "link": "https://mega.nz/file/<handle>#<key>"}
{"type": "https", "url": "https://..."}
{"type": "link"}                     can only be opened in a browser (homepage)
```

## native/kartframe.json

KartFrame (native Mario Kart Wii) builds Pulsar packs into its own game; its Mods page lists the packs of this block. tools/build.py checks it against the entries and writes it into catalog/mods.json as top-level `"native": {"kartframe": ...}`, beside `schema` and `mods`, so apps that read only those two keys never see it. It is not a field of an entry: an entry with an unknown field is dropped by older apps.

```
{"schema": 1, "packs": [pack, ...]}
```

A pack:

| Field | |
|---|---|
| `id` | `[a-z0-9-]`, at most 40, not `base`. KartFrame's folder and profile name: never change it once released |
| `name` | what the Mods page shows, at most 48 |
| `game_id` | the disc KartFrame builds it on (`RMCP01`); every edition's entry must list it |
| `product` | `pulsar` (default) or `retro-rewind` (Retro Rewind's own behaviour) |
| `status` | `works` or `testing` |
| `link`, `link_label` | optional: an https page for editions KartFrame cannot download, and its button (at most 40) |
| `install` | optional, only `{"type": "retro_rewind_feed"}` with product `retro-rewind`: installed and updated from Retro Rewind's own server instead of the entry's zip |
| `layout` | where the pack's files are, below |
| `editions` | one or more, in menu order; the first is the default |

`layout` (a pack's, overridden key by key by an edition's): `root` (the pack's folder inside the download, `.` default), `keep` (top folders kept from a zip; `apps/` never is), `code_pul` (the Pulsar Code.pul, from the download's top), `riivolution` (`{"xml", "options"}`, both optional: `xml` is inside `root`, and without it the entry's `xml` is used; `options` as `riivolution_options`, else the entry's; `null` for a pack without Riivolution, such as files from a disc image), `online_only_code_writes` (`0xADDRESS` for 4 bytes or `0xADDRESS+bytes`, at most 4096: code the pack writes only for its online login; KartFrame keeps those writes in memory). Paths are relative, with no `..`.

An edition:

| Field | |
|---|---|
| `id`, `name` | `[a-z0-9-]` unique in the pack; the name at most 32 |
| `tooltip` | optional, at most 100: what sets it apart. Mark what was not checked here `(unverified)` |
| `entry` | optional: the id of a `riivolution` entry. The download, `size`, `xml`, `riivolution_options` and the version (`version`, else `updated`) come from it, so a bump of the entry is the update |
| `format` | without `entry`: `riivolution` (default) or `disc` (files from the player's own disc image) |
| `size` | without `entry`: about how big the player's file is, in bytes |
| `layout` | optional, as above |

An edition without `entry` is added from the player's own file only. It carries no address of any kind: no source, no download link, never a disc image's. The pack's `link` is a page, never a file.

`--fetch` also opens every pack's `link`.

## native/botovr.json

Boto VR's Mods list shows these packs in place of their editions' entries: one row, an Edition menu, Add from File and the `link` row. The same packs and editions as KartFrame's block, so both apps offer the same choices. Written into catalog/mods.json as `"native": {"botovr": ...}`; Boto VR builds without it show the entries as before.

```
{"schema": 1, "packs": [pack, ...]}
```

A pack: `id` (`[a-z0-9-]`, not an entry's id: Boto VR keeps the chosen edition under it), `name` (at most 48), `link` and `link_label` as KartFrame's, `install` (optional, only `{"type": "retro_rewind_feed"}`: installed from Retro Rewind's own server and updated from it, one edition only), `editions` (one to eight, in menu order; the first is the default).

An edition: `id`, `name` (at most 32), `tooltip` (at most 100), and either `entry` (a `riivolution` entry, in no other edition; its download, size, xml, options and version) or `"format": "disc"` with an optional `size` (the player's own disc image: Boto VR sends the player to Games > Add Folder). It carries no address of any kind. Every pack has at least one edition with an entry.

An entry in an edition stays a normal entry, so apps without packs still list it.

## Rules

- Open every address before adding an entry. No guesses: no page, no entry.
- Codes: copied exactly, with their revision. Where the source gives none, `notes` say so.
- Other people's work: link to the author. A file is copied here only with the author's permission or a licence that allows it. Codes are credited.
- No game files, and nothing that carries a game's own data.
