# Music implementation plan

## Goal

Make Harmonize a usable music player on the phone with two sources:

1. **Saved music:** find a music torrent, send its magnet link to qBittorrent, import its audio files into the server library, and play them from the server.
2. **YouTube playback:** search for a song and start listening immediately. The server resolves and relays the audio; the phone never needs the YouTube media URL or a complete downloaded file.

Both sources should use one player and queue. Saved tracks remain available in the library; a YouTube search result is temporary unless the user explicitly saves it to a playlist or favorites. Saving a YouTube item means saving its ID and metadata, not downloading its media.

## What the repo already has

- FastAPI routes for YouTube and magnet search, qBittorrent management, a `/api/media/audio` list, and a `/api/stream/{id}` route.
- `MediaEntry` already distinguishes audio/video, source, and song/audiobook. qBittorrent requests already carry `type` and `audio_type`.
- The MAUI app has an `AudioLibraryPage`, `MediaElementPage`, local SQLite storage, and a `HarmonizeClient`.

The gaps are concrete: `SUPPORTED_EXTENSIONS` excludes audio, qBittorrent's multi-file import assumes video/subtitles, and the stream route labels every file `audio/mp3` and has no explicit seek/range handling. The app's audio path is local-file oriented; one path calls `GetMediaBytes`, which buffers the entire file. YouTube search exists, but the YouTube download router is not registered in `main.py`. This plan does not depend on that download route.

## Playback contract

Use a stable server URL for every playable item:

| Item | Phone requests | Server behavior |
| --- | --- | --- |
| Saved track | `GET /api/audio/tracks/{id}/stream` | Serve the stored audio file with its real MIME type, length, `HEAD`, and byte ranges (`206`, `Content-Range`, `416`). |
| YouTube result | `GET /api/audio/youtube/{video_id}/stream` | Resolve a compatible audio-only format with `yt-dlp`, request only the bytes needed upstream, and relay them to the client. |

The server owns source selection and any source URL refresh. Do not persist YouTube's resolved media URL: it can expire. Close the upstream request when the phone disconnects. Keep memory use bounded to small chunks, avoid whole-track buffering/transcoding, and return a clear playback error if no compatible audio-only format is available. Start with on-demand songs; live broadcasts and formats requiring a manifest/transcode are a later extension.

The player needs a URL it can open directly. Verify whether MAUI MediaElement can send the app's Basic auth header on Android and iOS. If it cannot, issue a short-lived, single-track playback token from an authenticated API call, scoped to the stream endpoint and refreshed when needed. Avoid putting the main username/password in a playback URL. Test token expiry during pause/seek and suppress playback tokens from access logs.

### Playback proof of concept, without YouTube first

Start with a known-good MP3 or M4A fixture on the server. Serve it over the planned Harmonize HTTP endpoint in bounded chunks, including `Content-Type`, `Content-Length`, `Accept-Ranges`, and `206 Content-Range` responses. Point a minimal MAUI `MediaElement` at that URL with `MediaSource.FromUri(...)`. On a real Android phone, then iOS, confirm playback starts before the full file transfers, duration appears, seeking triggers range requests, pause/resume works, and disconnect stops the response. Log request headers, response ranges, bytes sent, and timing on the server. Test the chosen authentication approach on this local fixture too. This validates server-to-phone streaming without any YouTube dependency.

Next, use a second local HTTP endpoint as a fake upstream media source and have Harmonize relay it to the same MAUI player. Exercise upstream range forwarding, cancellation, and a simulated expired URL. This validates the proxy behavior while remaining deterministic.

Only then test one real YouTube song end to end: `yt-dlp` extraction without download, audio-only format choice, upstream `Range` support, and relay playback on both phones. If the player cannot consume the selected format as a simple byte stream, add a server-owned HLS/DASH or remux path and repeat the test. The local-file test proves the MAUI HTTP player works; it cannot prove that YouTube's chosen format or expiring source URL will work.

Kodi's YouTube add-on is a useful model for resolving and selecting streams. Its current releases use DASH/HLS with Kodi's InputStream Adaptive, which is a different player stack from MAUI. We should copy the **server-resolves-at-play-time** idea, not copy the add-on or expose its playback URL to the phone.

## Work packages

### 1. Library model and API

- Keep `MediaEntry` as the common library record. Add nullable music fields for title, artist, album, track/disc number, duration, and artwork; add a migration for existing SQLite databases instead of relying on `create_all` to alter tables. Preserve old video entries.
- Make `GET /api/media/audio` paged and searchable, with filters for song/audiobook and source. Return enough metadata for lists and the player. Keep existing clients working while adding fields.
- Add an explicit music item model for saved YouTube IDs if playlist/favorite support needs records without `absolute_path`; avoid fake file paths in `MediaEntry`.
- Make playlist membership and playback order usable for both stored tracks and saved YouTube references. Complete add/remove/list/reorder endpoints as needed.

### 2. Torrent acquisition and import

- Reuse the existing Pirate Bay/1337x search and qBittorrent flow for the first release. Add a music category/filter in the app, plus paste-magnet input so the feature still works when a scraper changes. The provider can be changed later without changing import/playback APIs.
- Submit qBittorrent requests with `type=audio` and `audio_type=song` (or audiobook when chosen). Show download status, errors, and completion from the existing qBittorrent/job APIs.
- Add an explicit supported audio extension set (initially MP3, M4A/AAC, FLAC, OGG, and Opus after player compatibility checks). Route single and multi-file torrents through an audio importer. Walk album folders, skip artwork/readme/unrelated files, keep one `MediaEntry` per audio file, and prevent duplicate imports on retries.
- Store tracks under an audio library path using collision-safe names; retain original format. Extract embedded tags and artwork with the existing `mutagen`/Pillow dependencies. Use filename/folder fallbacks when tags are missing. Provide edit fields for imperfect metadata.
- Keep the source torrent/hash relationship so users can tell which download produced a track. Decide explicitly whether deleting a torrent also deletes imported files; default to retaining library files.

### 3. Server playback

- Replace the generic audio behavior in `/api/stream/{id}` or add the dedicated saved-track route above. Validate the track and path, infer MIME type, implement `HEAD` and byte ranges, and stream from disk in bounded chunks. No full-file response assembly.
- Add a YouTube audio resolver service that uses the existing `yt-dlp` dependency without downloading. Select a phone-compatible audio-only format, cache resolution metadata briefly, retry once when an upstream URL expires, and relay ranges/status/content type correctly. Set timeouts and handle client cancellation.
- Add a small playback descriptor endpoint if needed to return the stream URL/token, MIME type, duration, and source to the client. Keep third-party URLs and credentials on the server.

### 4. MAUI music experience

- Put Music in the shell navigation. Build a library view with search, artist/album grouping, artwork, and visible download/import state. Add a search view with **YouTube** and **Torrents** tabs. Results should offer Play now, Add to queue, Save to playlist, or Download torrent as appropriate.
- Refactor `MediaManager`/`HarmonizeClient` so playback supplies a URI to `MediaElement` instead of calling `GetMediaBytes` or requiring a local `LocalMediaEntry`. Keep local file playback as an optional offline path, not the default for server music.
- Introduce one queue/player service shared across pages. Support play/pause, next/previous, seek, now-playing metadata/artwork, loading/error states, and automatic next-track playback. Fix the current skip commands, which change an index but do not select the next entry.
- Refresh playback URLs/tokens when replaying or resuming YouTube tracks. Verify background audio and phone lock-screen controls on Android and iOS; add platform-specific audio session/notification setup if the current toolkit player does not provide it.
- Complete basic playlist creation, add/remove, ordering, and playback from the client. Show saved tracks and saved YouTube references together.

## Delivery order and acceptance checks

1. **Playback spike:** prove local-file HTTP playback and seeking on a real phone, then relay from a fake local upstream, then try YouTube. Record the chosen format/protocol and auth approach before committing to the API shape.
2. **Saved-track foundation:** migrate schema, import one single-file and one multi-file music torrent, list the resulting tracks, and stream them with range requests.
3. **Player and library:** play saved tracks in MAUI without downloading them first; queue, seek, skip, and resume work on Android and iOS.
4. **YouTube search and playback:** select a search result and hear it promptly through the server relay. Verify that the phone receives only the Harmonize URL and that the server stops fetching after disconnect.
5. **Playlists and polish:** mixed-source playlists, metadata editing, artwork, background controls, useful empty/error states, and recovery from expired YouTube URLs or unavailable torrents.

Add focused API tests for audio import, pagination, MIME/range responses, token scoping, relay disconnects, and upstream expiry. Mock qBittorrent/YouTube for repeatable tests; keep a small manual smoke test for real provider and phone playback. The existing `test/` suite expects a live server and external services, so it should not be the only gate.

## Decisions to settle during implementation

- First supported phone audio formats and whether FLAC/Opus require remuxing on either platform. The playback spike should settle this.
- How much metadata to fetch from MusicBrainz versus embedded tags. Start with embedded tags and manual edits.
- Whether offline downloads are wanted after streaming works. This plan keeps them optional and separate from torrent storage on the server.

## References

- [Kodi YouTube add-on](https://github.com/anxdpanic/plugin.video.youtube) and [release notes describing DASH/HLS playback](https://github.com/anxdpanic/plugin.video.youtube/releases).
- [yt-dlp extractor information dictionary](https://github.com/yt-dlp/yt-dlp/blob/master/CONTRIBUTING.md), which includes media URLs and available formats.
