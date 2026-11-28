# TorrServer stream

TorrServer with its built-in player, a proxy in front of it, and a Homepage dashboard. This is the streaming half of [media-center-demo](https://github.com/Hi5808/media-center-demo). Seerr, Jellyfin, Sonarr, Radarr, Prowlarr, and Transmission are cards on the dashboard and open that repo to be installed. They do not run in this compose.

## Run

Requires Docker Compose.

```sh
./up.sh
```

The first run writes `.env` and stops. Set `BIND_IP`, and add that host with port `7575` to `HOMEPAGE_ALLOWED_HOSTS`, then run `./up.sh` again.

- Homepage: `http://BIND_IP:7575/`
- Player: `http://BIND_IP:8090/`

TorrServer is not published on its own port. The dashboard card opens the player. The notes under the card explain **Open link** and **Play using VLC**. A **HUD** button in the footer switches the cyberpunk skin off and back on. Homepage is pinned to v2.8.0.

`DATA_ROOT/torrserver` holds TorrServer config and the torrent list. The piece cache stays in RAM on the machine running this compose. `UseDisk` stays off.

## Playback

The image is TorrServer MatriX.152 with GStreamer, so **Play** opens the in-page player.

The proxy checks the video element:

- iPhone, iPad, and Safari on a Mac report native HLS and HEVC. The page plays the original stream and the viewing device decodes it. VLC on the iPhone does the same: kino, or whichever host runs this stack, does not transcode.
- Chrome, Edge, and Firefox on a PC or Android do not play that HLS natively. The proxy transcodes that viewer to H.264 Baseline and AAC with ffmpeg. Each of those viewers costs CPU on the host.

**Open link** is the raw file URL. The browser saves the file. **Settings → Players → Prompt to open video in VLC** adds a **VLC** button that opens the stream in VLC.

amd64 and arm64 are supported.
