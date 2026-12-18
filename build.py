"""Build Media Station X JSON files from the router's MiniDLNA library.

Run once on the PC. Generated JSON files are static and can be uploaded to
GitHub Pages (repo named "msx"). Video links point directly to the router's
MiniDLNA over LAN, so no PC is needed to watch.
"""

import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET

DLNA = "http://192.168.1.1:8200/ctl/ContentDir"
ROOT_ID = "2$15"          # "Folders" -> download + torrent (all videos)
USERNAME = "OMentor"
PAGES_URL = f"https://{USERNAME}.github.io/msx/data/videos.json"
MOVIES_URL = f"https://{USERNAME}.github.io/msx/data/movies.json"
MENU_URL = f"https://{USERNAME}.github.io/msx/data/menu.json"
OUT = os.path.dirname(os.path.abspath(__file__))

SOAP = """<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:Browse xmlns:u="urn:schemas-upnp-org:service:ContentDirectory:1">
      <ObjectID>{oid}</ObjectID>
      <BrowseFlag>BrowseDirectChildren</BrowseFlag>
      <Filter>*</Filter>
      <StartingIndex>0</StartingIndex>
      <RequestedCount>1000</RequestedCount>
      <SortCriteria></SortCriteria>
    </u:Browse>
  </s:Body>
</s:Envelope>
"""

NS = {
    "d": "urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/",
    "dc": "http://purl.org/dc/elements/1.1/",
}


def browse(oid):
    body = SOAP.format(oid=html.escape(oid)).encode("utf-8")
    req = urllib.request.Request(
        DLNA,
        data=body,
        headers={
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPACTION": '"urn:schemas-upnp-org:service:ContentDirectory:1#Browse"',
        },
    )
    with urllib.request.urlopen(req, timeout=20) as res:
        raw = res.read().decode("utf-8", "replace")
    root = ET.fromstring(raw)
    result = root.find(".//{*}Result")
    if result is None or not result.text:
        return [], []
    didl = ET.fromstring(html.unescape(result.text))
    containers, items = [], []
    for c in didl.findall("d:container", NS):
        containers.append((c.get("id"), c.findtext("dc:title", default="", namespaces=NS)))
    for item in didl.findall("d:item", NS):
        res_el = item.find("d:res", NS)
        if res_el is None or not res_el.text:
            continue
        url = res_el.text.strip()
        if "/MediaItems/" not in url:
            continue
        size = int(res_el.get("size") or 0)
        items.append({
            "title": item.findtext("dc:title", default="", namespaces=NS),
            "url": url,
            "size": size,
        })
    return containers, items


def human(size):
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return f"{int(value)} {unit}" if unit == "Б" else f"{value:.1f} {unit}".replace(".", ",")
        value /= 1024
    return str(size)


def make_pages(root_id=ROOT_ID):
    pages = []
    todo = [(root_id, "Фильмы")]
    seen = set()
    total = 0
    while todo:
        oid, label = todo.pop(0)
        if oid in seen:
            continue
        seen.add(oid)
        containers, items = browse(oid)
        for child_id, child_title in containers:
            todo.append((child_id, child_title))
        if not items:
            continue
        items.sort(key=lambda x: x["title"].lower())
        page = {
            "headline": label,
            "template": {
                "type": "separate",
                "layout": "0,0,2,4",
                "icon": "msx-white-soft:movie",
                "color": "msx-glass",
                "truncation": "title",
            },
            "items": [],
        }
        for item in items:
            page["items"].append({
                "title": item["title"],
                "titleHeader": "Фильм",
                "titleFooter": human(item["size"]),
                "playerLabel": item["title"],
                "action": "video:" + item["url"],
            })
            total += 1
        pages.append(page)
    return pages, total


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    pages, total = make_pages(ROOT_ID)
    movies, movie_total = make_pages("2$15$1")
    write_json(os.path.join(OUT, "start.json"), {
        "name": "Диск роутера",
        "version": "1.0.0",
        "parameter": f"menu:{MENU_URL}",
        "welcome": "start",
        "launcher": {"icon": "movie", "color": "msx-black-soft"},
    })
    write_json(os.path.join(OUT, "data", "menu.json"), {
        "headline": "Диск роутера",
        "menu": [
            {"icon": "movie", "label": "Фильмы с диска", "data": MOVIES_URL},
            {"icon": "view-stream", "label": "Все видео", "data": PAGES_URL},
        ],
    })
    for filename, content in (("videos.json", pages), ("movies.json", movies)):
        write_json(os.path.join(OUT, "data", filename), {
            "name": "Видео",
            "version": "1.0.0",
            "type": "pages",
            "cache": False,
            "restore": False,
            "pages": content,
        })
    print(f"all: pages={len(pages)} videos={total}; movies: pages={len(movies)} videos={movie_total}")


if __name__ == "__main__":
    main()
