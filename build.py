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


def collect_items(root_id):
    items = []
    todo = [root_id]
    seen = set()
    while todo:
        oid = todo.pop(0)
        if oid in seen:
            continue
        seen.add(oid)
        containers, found = browse(oid)
        for child_id, _ in containers:
            todo.append(child_id)
        items.extend(found)
    items.sort(key=lambda x: x["title"].lower())
    return items


def make_items(root_id):
    result = []
    for item in collect_items(root_id):
        result.append({
            "title": item["title"],
            "titleFooter": human(item["size"]),
            "badge": "HD",
            "badgeColor": "msx-blue-soft",
            "stamp": "{ico:play-arrow}",
            "stampColor": "msx-black-soft",
            "playerLabel": item["title"],
            "action": "video:" + item["url"],
        })
    return result


def content(name, headline, items):
    return {
        "name": name,
        "version": "1.0.2",
        "type": "pages",
        "headline": headline,
        "cache": False,
        "restore": False,
        "preload": "next",
        "background": "https://msx.benzac.de/img/bg1.jpg",
        "template": {
            "type": "separate",
            "layout": "0,0,2,3",
            "color": "msx-black-soft",
            "imageFiller": "cover",
            "image": "",
            "icon": "msx-white-soft:movie",
            "iconSize": "large",
            "titleHeader": "{col:msx-white-soft}?????",
            "titleFooter": "",
            "badge": "",
            "badgeColor": "msx-blue-soft",
            "stamp": "{ico:play-arrow}",
            "stampColor": "msx-black-soft",
            "truncation": "title",
            "wrapperColor": "msx-black",
            "progress": -1,
        },
        "items": items,
    }


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    all_items = make_items(ROOT_ID)
    movie_items = make_items("2$15$1")
    write_json(os.path.join(OUT, "start.json"), {
        "name": "Кинозал",
        "version": "1.0.1",
        "parameter": f"menu:{MENU_URL}",
        "welcome": "none",
        "launcher": {"icon": "local-movies", "color": "msx-black-soft"},
    })
    write_json(os.path.join(OUT, "data", "menu.json"), {
        "headline": "Кинозал",
        "style": "overlay",
        "background": "https://msx.benzac.de/img/bg1.jpg",
        "menu": [
            {
                "icon": "local-movies",
                "label": "Фильмы с диска",
                "data": MOVIES_URL,
            },
            {
                "icon": "video-library",
                "label": "Все видео",
                "data": PAGES_URL,
            },
        ],
    })
    write_json(os.path.join(OUT, "data", "movies.json"), content("Фильмы", "Фильмы с диска", movie_items))
    write_json(os.path.join(OUT, "data", "videos.json"), content("Видео", "Все видео", all_items))
    print(f"all={len(all_items)} movies={len(movie_items)}")


if __name__ == "__main__":
    main()
