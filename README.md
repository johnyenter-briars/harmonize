# Harmonize

### Server logs

The server writes one UTC dated file per day as `harmonize-YYYY-MM-DD.log`.
On Windows the files are in `server/harmonize/log/`; on Linux they are in
`/var/log/harmonize/`. The service account must be able to create and write
the Linux directory. For a systemd system service, `LogsDirectory=harmonize` creates
it with the service's ownership. `GET /api/logs?limit=100` returns the newest
lines, up to 1000, using the server's existing authentication setting.

### The Goal 

Content should be free and open. I dream of this future, naive as it is. 

### Complete Feature List
- [X] Integration with [QBT](https://www.qbittorrent.org/download)
- [X] Async background job monitoring / history
- [X] Integration with [Kodi's](https://kodi.wiki/view/Main_Page) [JSON RPC API](https://kodi.wiki/view/JSON-RPC_API)
    - [X] Multi-media control of Kodi 
    - [X] File transfer + delete from Kodi video library
- [X] Season and individual episode management
- [X] Sub title tracking (.srt files)
- [X] Integration with [TVC](https://github.com/johnyenter-briars/tvc) to control TV [libcec](https://github.com/Pulse-Eight/libcec)


### Incomplete Feature List

### User Experience 
- [ ] Bug in text input in remote control on android
- [ ] Smart front-end caching
- [ ] Unified stream / search audio or video
- [ ] Global access to 'currently playing media element'
- [ ] Storage space + management
- [ ] 'Discover' page
- [ ] Enhanced metadata tagging
- [ ] Support manual import 

### Audio
- [ ] Play on mobile + rotate
- [ ] Support podcasts
- [ ] Implement youtube download without ip blocking
- [ ] Playlist management
- [ ] Similar search / manage as video

### Video
- [ ] Play on mobile + rotate