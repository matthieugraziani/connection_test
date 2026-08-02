#!/usr/bin/env python3
from __future__ import annotations

import argparse
import concurrent.futures
import json
import statistics
import time
import urllib.error
import urllib.request

BASE_URL = "https://speed.cloudflare.com"
CHUNK_SIZE = 1 << 16                  # 64 KiB per read
DOWNLOAD_REQUEST_SIZE = 50_000_000    # ask for 50 MB per download request
UPLOAD_PAYLOAD_SIZE = 2_000_000       # send 2 MB per upload request
NETWORK_ERRORS = (urllib.error.URLError, OSError)


def _open(url: str, data: bytes | None = None, timeout: int = 20):
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": "connection_test/1.0"},
    )
    if data is not None:
        req.add_header("Content-Type", "application/octet-stream")
    return urllib.request.urlopen(req, timeout=timeout)


def measure_ping(samples: int = 10) -> dict | None:
    """Round-trip time to the test server, in milliseconds."""
    times = []
    url = f"{BASE_URL}/__down?bytes=0"
    for _ in range(samples):
        start = time.perf_counter()
        try:
            with _open(url, timeout=5) as resp:
                resp.read()
        except NETWORK_ERRORS:
            continue
        times.append((time.perf_counter() - start) * 1000)
    if not times:
        return None
    return {
        "min_ms": round(min(times), 1),
        "avg_ms": round(statistics.mean(times), 1),
        "max_ms": round(max(times), 1),
        "jitter_ms": round(statistics.pstdev(times), 1) if len(times) > 1 else 0.0,
    }


def _download_worker(stop_at: float) -> int:
    total = 0
    url = f"{BASE_URL}/__down?bytes={DOWNLOAD_REQUEST_SIZE}"
    while time.perf_counter() < stop_at:
        try:
            with _open(url, timeout=30) as resp:
                while time.perf_counter() < stop_at:
                    chunk = resp.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
        except NETWORK_ERRORS:
            break
    return total


def measure_download(duration: float = 6.0, connections: int = 4) -> float:
    """Returns download speed in Mbps, using several parallel streams for
    a fixed duration (closer to how real speed tests measure sustained
    throughput than a single fixed-size download)."""
    stop_at = time.perf_counter() + duration
    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=connections) as pool:
        futures = [pool.submit(_download_worker, stop_at) for _ in range(connections)]
        total_bytes = sum(f.result() for f in futures)
    elapsed = time.perf_counter() - start
    return (total_bytes * 8 / elapsed / 1_000_000) if elapsed > 0 else 0.0


def _upload_worker(stop_at: float) -> int:
    payload = b"0" * UPLOAD_PAYLOAD_SIZE
    total = 0
    url = f"{BASE_URL}/__up"
    while time.perf_counter() < stop_at:
        try:
            with _open(url, data=payload, timeout=30) as resp:
                resp.read()
            total += len(payload)
        except NETWORK_ERRORS:
            break
    return total


def measure_upload(duration: float = 6.0, connections: int = 2) -> float:
    """Returns upload speed in Mbps, using several parallel streams."""
    stop_at = time.perf_counter() + duration
    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=connections) as pool:
        futures = [pool.submit(_upload_worker, stop_at) for _ in range(connections)]
        total_bytes = sum(f.result() for f in futures)
    elapsed = time.perf_counter() - start
    return (total_bytes * 8 / elapsed / 1_000_000) if elapsed > 0 else 0.0


def run(duration: float, connections: int, verbose: bool) -> dict:
    results: dict = {}

    if verbose:
        print("Ping...", end=" ", flush=True)
    results["ping"] = measure_ping()
    if verbose:
        p = results["ping"]
        print(f"{p['avg_ms']} ms (jitter {p['jitter_ms']} ms)" if p else "no response")

    if verbose:
        print("Download...", end=" ", flush=True)
    results["download_mbps"] = round(measure_download(duration, connections), 2)
    if verbose:
        print(f"{results['download_mbps']} Mbps")

    if verbose:
        print("Upload...", end=" ", flush=True)
    results["upload_mbps"] = round(measure_upload(duration, max(1, connections // 2)), 2)
    if verbose:
        print(f"{results['upload_mbps']} Mbps")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="A tiny connection test with no `speedtest` dependency "
                     "(uses Cloudflare's public test endpoints)."
    )
    parser.add_argument("--duration", type=float, default=6.0,
                         help="Seconds spent on each of the download/upload "
                              "measurements (default: 6)")
    parser.add_argument("--connections", type=int, default=4,
                         help="Parallel connections used for download (default: 4)")
    parser.add_argument("--json", action="store_true",
                         help="Print machine-readable JSON only")
    args = parser.parse_args()
    connections = max(1, args.connections)

    try:
        results = run(args.duration, connections, verbose=not args.json)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        return

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print("\nSummary")
        print(f"  Ping:     {results['ping']['avg_ms']} ms" if results["ping"] else "  Ping:     n/a")
        print(f"  Download: {results['download_mbps']} Mbps")
        print(f"  Upload:   {results['upload_mbps']} Mbps")


if __name__ == "__main__":
    main()
