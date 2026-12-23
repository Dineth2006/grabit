"""Submit an existing listing's release ZIP for review. Never used by desktop setup."""
import json
import os
from pathlib import Path
import re
import sys
import time
from zipfile import ZipFile

import requests


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing {name}")
    return value


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid store identifier")
    return value


def request(method, url, **kwargs):
    response = requests.request(method, url, timeout=90, allow_redirects=False, **kwargs)
    if not 200 <= response.status_code < 300:
        raise RuntimeError(f"Store request failed with HTTP {response.status_code}")
    return response


def chrome(package):
    publisher = identifier(required("CHROME_PUBLISHER_ID"))
    item = identifier(required("CHROME_EXTENSION_ID"))
    token = request("POST", "https://oauth2.googleapis.com/token", data={
        "client_id": required("CHROME_CLIENT_ID"),
        "client_secret": required("CHROME_CLIENT_SECRET"),
        "refresh_token": required("CHROME_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    base = "https://chromewebstore.googleapis.com"
    path = f"/v2/publishers/{publisher}/items/{item}"
    state = request("POST", base + "/upload" + path + ":upload",
                    headers={**headers, "Content-Type": "application/zip"},
                    data=package).json()["uploadState"]
    for _ in range(60):
        if state == "SUCCEEDED":
            request("POST", base + path + ":publish", headers=headers, json={})
            return
        if state not in ("IN_PROGRESS", "UPLOAD_IN_PROGRESS"):
            raise RuntimeError("Check the Chrome Web Store upload in the dashboard")
        time.sleep(10)
        state = request("GET", base + path + ":fetchStatus", headers=headers).json()["lastAsyncUploadState"]
    raise TimeoutError("Check Chrome upload status before retrying")


def edge(package):
    product = identifier(required("EDGE_PRODUCT_ID"))
    base = f"https://api.addons.microsoftedge.microsoft.com/v1/products/{product}/submissions"
    headers = {"Authorization": "ApiKey " + required("EDGE_API_KEY"),
               "X-ClientID": required("EDGE_CLIENT_ID")}

    def submit(url, content_type, body):
        response = request("POST", url, headers={**headers, "Content-Type": content_type}, data=body)
        operation = identifier(response.headers["Location"].rstrip("/").split("/")[-1])
        for _ in range(60):
            time.sleep(10)
            result = request("GET", url + "/operations/" + operation, headers=headers).json()
            if result["status"] == "Succeeded":
                return
            if result["status"] == "Failed":
                raise RuntimeError("Check Edge submission in Partner Center")
        raise TimeoutError("Check Edge operation status before retrying")

    submit(base + "/draft/package", "application/zip", package)
    submit(base, "text/plain", "Requires GrabIt for Windows from https://github.com/Dineth2006/grabit/releases/latest. "
           "Open the desktop app, then use the toolbar popup to send a public file link.")


def run(store, version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or os.getenv("GITHUB_REF") != "refs/tags/v" + version:
        raise ValueError("Expected a matching release tag")
    path = Path("output") / version / f"GrabIt-Extension-{version}.zip"
    with ZipFile(path) as archive:
        if json.loads(archive.read("manifest.json"))["version"] != version or archive.testzip():
            raise ValueError("Invalid extension release")
    {"chrome": chrome, "edge": edge}[store](path.read_bytes())


if __name__ == "__main__":
    run(*sys.argv[1:])
