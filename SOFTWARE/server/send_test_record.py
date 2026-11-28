"""Send a 3-second MIT-BIH excerpt to the server in the device's format (plan 8.3).

usage (from SOFTWARE/server, with $env:ECG_API_KEY set):
  python send_test_record.py 100 60          record 100, starting at 60 s
  python send_test_record.py 221 --afib      start inside the first atrial fibrillation episode
  python send_test_record.py 221 --rhythms   list the rhythm annotations of a record

Records come from ml/data/mitdb if ml/build_dataset.py has downloaded them, otherwise
they are streamed from PhysioNet (internet needed).
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

import physionet

URL = os.environ.get("ECG_URL", "http://127.0.0.1:5000/api/records")


def send(record, start_s, key):
    body = json.dumps({"device_id": f"mitdb-{record}", "fs": 250,
                       "samples": physionet.excerpt(record, start_s)}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json", "X-API-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            res = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        sys.exit(f"HTTP {exc.code}: {exc.read().decode()}")
    except urllib.error.URLError as exc:
        sys.exit(f"Server not reachable at {URL}: {exc.reason}")
    beats = physionet.beats_between(record, start_s, start_s + 3)
    print(f"record {record} at {start_s:.0f} s (annotated beats: {''.join(beats)}) -> "
          f"ID {res['id']}: {res['label']}, {res['bpm']} BPM")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("record")
    ap.add_argument("start", type=float, nargs="?", default=60.0, help="start in seconds (default 60)")
    ap.add_argument("--afib", action="store_true", help="start 1 s into the first (AFIB episode")
    ap.add_argument("--rhythms", action="store_true", help="only list the rhythm annotations")
    args = ap.parse_args()

    if args.rhythms:
        samples, symbols, aux = physionet.read_annotations(args.record)
        for s, note in zip(samples, aux):
            if note:
                print(f"{s / physionet.MITDB_FS:7.1f} s  {note}")
        return
    key = os.environ.get("ECG_API_KEY")
    if not key:
        sys.exit("Set $env:ECG_API_KEY to the key the server uses.")
    start = args.start
    if args.afib:
        episodes = [e for e in physionet.rhythm_episodes(args.record, "(AFIB") if e[1] - e[0] >= 5]
        if not episodes:
            sys.exit(f"Record {args.record} has no atrial fibrillation episode of 5 s or more.")
        start = episodes[0][0] + 1.0
    send(args.record, start, key)


if __name__ == "__main__":
    main()
