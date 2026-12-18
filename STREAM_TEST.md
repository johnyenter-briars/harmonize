# Phone streaming smoke test

The test plays `stream_test_haunted_dolls_house.mp3` through the Harmonize server. It uses a 30-minute playback token, so the media URL does not contain the server username or password. The server logs requested ranges and bytes sent.

1. Start the updated API from `server/harmonize` with `python main.py`. Its normal `config.json` and `secrets.json` are required. The fixture is found automatically when the server runs from this checkout. If the API runs on another machine, copy the MP3 there and set `HARMONIZE_STREAM_TEST_FILE` to its absolute path before starting the API.
2. In the app's **Settings**, set **Domain Name** to the server's LAN IP or hostname (not `127.0.0.1` on the phone), **Port** to the API port, and the normal server username/password. Leave **UrlPrefix** empty when connecting directly to port 8000; use the proxy prefix only when connecting through a reverse proxy.
3. Deploy the updated Android app from Visual Studio. Open **Stream Test** in the flyout and tap **Play test MP3**. The page should report that the media opened and show its position advancing.
4. Tap **Seek to middle** and check the API log for a new `range=bytes=...` line with status `206`. Pause, resume with the built-in player control, and navigate away. The API logs how many bytes it sent for each request.

If the page says playback failed, check the server address, credentials, and whether the phone can reach the server. A missing fixture returns 404 when the session is requested. This test validates local-file streaming to MAUI; YouTube source resolution is a later step.

Android and Windows MAUI builds now target .NET 10. The Windows helper is `scripts/run-maui-windows.ps1`.
