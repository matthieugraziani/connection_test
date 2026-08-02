# <p align="center">Connection Test</p>

A tiny internet speed test with **no dependency on the `speedtest` / `speedtest-cli` package** — in fact, no third-party dependency at all. It only uses the Python standard library.

It measures ping, download and upload speed by talking directly to Cloudflare's public speed-test endpoints — the same ones used by [speed.cloudflare.com](https://speed.cloudflare.com) and Cloudflare's own open-source [`@cloudflare/speedtest`](https://github.com/cloudflare/speedtest) npm package.

```
GET  https://speed.cloudflare.com/__down?bytes=N   → download N bytes
POST https://speed.cloudflare.com/__up             → upload
```

## Requirements

- Python 3.8+
- Nothing to install. No `pip install`, no API key.

## Usage

```bash
python3 app.py
```

Example output:

```
Ping... 304.4 ms (jitter 557.3 ms)
Download... 609.51 Mbps
Upload... 110.01 Mbps

Summary
  Ping:     304.4 ms
  Download: 609.51 Mbps
  Upload:   110.01 Mbps
```

### Options

| Flag            | Description                                                | Default |
|-----------------|-------------------------------------------------------------|---------|
| `--duration`    | Seconds spent on each of the download/upload measurements   | `6`     |
| `--connections` | Parallel connections used for download (upload uses half)   | `4`     |
| `--json`        | Print machine-readable JSON only, no progress output         | off     |

```bash
python3 app.py --duration 10 --connections 8
python3 app.py --json
```

## How it works

- **Ping** — sends repeated small `GET` requests and times the round trip.
- **Download** — opens several parallel connections and streams data for a *fixed duration* rather than a fixed file size. This is closer to how real speed tests measure sustained throughput, and avoids under-measuring fast connections.
- **Upload** — same idea in reverse: `POST`s fixed-size chunks for a fixed duration, across parallel connections.
- Speed is reported as `bytes transferred × 8 ÷ elapsed time`, converted to Mbps.

## Notes

- This uses Cloudflare's public infrastructure, so please be reasonable about how often and how long you run it.
- Results depend on your network, routing to Cloudflare, and local system load — treat them as an estimate, like any speed test.
- No data is written to disk and no analytics are collected by this script.

## License

MIT — see [LICENSE](LICENSE).
