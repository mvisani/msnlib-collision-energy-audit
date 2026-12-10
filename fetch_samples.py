#!/usr/bin/env python3
"""Download a few library .raw files from each MSnLib raw Zenodo archive.

Uses HTTP range requests to read each zip's central directory and extract
single members, so the multi-GB archives are never downloaded in full.
Picks, per archive, the smallest and the median-sized non-blank .raw file.

Usage: python fetch_samples.py [OUT_DIR]   (default: data/)
"""
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile

RECORDS = {
    "positive": "13785391",  # MsnLib raw positive
    "negative": "13891125",  # MsnLib raw negative
}
BLANK = re.compile(r"MeOH|QC|blank|solvent", re.IGNORECASE)


def urlopen(req):
    delay = 30
    for _ in range(12):
        try:
            return urllib.request.urlopen(req)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(max(delay, int(e.headers.get("Retry-After") or 0)))
            delay = min(delay * 2, 300)
    raise RuntimeError(f"Zenodo kept rate-limiting {req.full_url}")


class RangeFile(io.RawIOBase):
    def __init__(self, url, size):
        self.url, self.size, self.pos = url, size, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = (off, self.pos + off, self.size + off)[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size or not len(buf):
            return 0
        end = min(self.size, self.pos + len(buf)) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        data = urlopen(req).read()
        buf[: len(data)] = data
        self.pos += len(data)
        return len(data)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "data"
    os.makedirs(out, exist_ok=True)
    for polarity, rid in RECORDS.items():
        meta = json.load(urlopen(f"https://zenodo.org/api/records/{rid}"))
        for f in meta["files"]:
            z = zipfile.ZipFile(io.BufferedReader(RangeFile(f["links"]["self"], f["size"]), 1 << 20))
            raws = sorted(
                (i for i in z.infolist() if i.filename.endswith(".raw") and not BLANK.search(i.filename)),
                key=lambda i: i.file_size,
            )
            for info in (raws[0], raws[len(raws) // 2]):
                path = os.path.join(out, os.path.basename(info.filename))
                if not (os.path.exists(path) and os.path.getsize(path) == info.file_size):
                    with open(path, "wb") as fh:
                        fh.write(z.read(info))
                print(f"{polarity}\t{f['key']}\t{os.path.basename(path)}", flush=True)


if __name__ == "__main__":
    main()
