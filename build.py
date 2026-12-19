# -*- coding: utf-8 -*-
import html, json, os, hashlib, urllib.request, xml.etree.ElementTree as ET

DLNA = "http://192.168.1.1:8200/ctl/ContentDir"
DOWNLOAD_ID = "2$15$1"
USERNAME = "OMentor"
BASE = f"https://{USERNAME}.github.io/msx/data"
TARGET = os.environ.get("MSX_OUT", r"C:\Users\Vitalii\Desktop\VPN\msx-host")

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
NS = {"d": "urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/", "dc": "http://purl.org/dc/elements/1.1/"}

def browse(oid):
    body = SOAP.format(oid=html.escape(oid)).encode("utf-8")
    req = urllib.request.Request(DLNA, data=body, headers={
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPACTION": '"urn:schemas-upnp-org:service:ContentDirectory:1#Browse"',
    })
    with urllib.request.urlopen(req, timeout=20) as res:
        raw = res.read().decode("utf-8", "replace")
    root = ET.fromstring(raw)
    result = root.find(".//{*}Result")
    if result is None or not result.text:
        return [], []
    didl = ET.fromstring(html.unescape(result.text))
    containers, items = [], []
    for c in didl.findall("d:container", NS):
        containers.append({"id": c.get("id"), "title": c.findtext("dc:title", default="", namespaces=NS)})
    for item in didl.findall("d:item", NS):
        res_el = item.find("d:res", NS)
        if res_el is None or not res_el.text:
            continue
        url = res_el.text.strip()
        if "/MediaItems/" not in url:
            continue
        items.append({
            "title": item.findtext("dc:title", default="", namespaces=NS),
            "url": url,
            "size": int(res_el.get("size") or 0),
        })
    return containers, items

def human(size):
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return f"{int(value)} {unit}" if unit == "Б" else f"{value:.1f} {unit}".replace(".", ",")
        value /= 1024
    return str(size)

def safe_name(oid):
    return hashlib.md5(oid.encode("utf-8")).hexdigest()[:12]

def folder_url(oid):
    return f"{BASE}/folders/{safe_name(oid)}.json"

def file_item(item):
    return {
        "label": item["title"],
        "icon": "movie",
        "action": "video:" + item["url"],
        "extensionLabel": human(item["size"]),
    }

def folder_item(container):
    return {
        "label": container["title"],
        "icon": "folder",
        "action": "content:" + folder_url(container["id"]),
        "extensionIcon": "msx-white-soft:chevron-right",
    }

def list_page(name, headline, items):
    return {
        "name": name,
        "type": "list",
        "headline": headline,
        "cache": False,
        "restore": True,
        "template": {
            "type": "control",
            "layout": "0,0,12,1",
            "color": "msx-black-soft",
            "icon": "movie",
            "progress": -1,
        },
        "items": items,
    }

def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")

def build_folder(oid, title, written):
    if oid in written:
        return
    written.add(oid)
    containers, items = browse(oid)
    containers.sort(key=lambda x: x["title"].lower())
    items.sort(key=lambda x: x["title"].lower())
    page_items = []
    for c in containers:
        page_items.append(folder_item(c))
        build_folder(c["id"], c["title"], written)
    for it in items:
        page_items.append(file_item(it))
    if not page_items:
        page_items = [{"type": "default", "label": "Пусто", "icon": "info", "action": "info:Папка пуста"}]
    write_json(os.path.join(TARGET, "data", "folders", safe_name(oid) + ".json"), list_page(title, title, page_items))

def main():
    os.makedirs(os.path.join(TARGET, "data", "folders"), exist_ok=True)
    containers, files = browse(DOWNLOAD_ID)
    containers.sort(key=lambda x: x["title"].lower())
    files.sort(key=lambda x: x["title"].lower())

    # Movies = direct files in download
    movie_items = [file_item(it) for it in files]
    if not movie_items:
        movie_items = [{"type": "default", "label": "Нет файлов", "icon": "info", "action": "info:В папке download нет файлов"}]
    write_json(os.path.join(TARGET, "data", "movies.json"), list_page("Фильмы", "Фильмы", movie_items))

    # Series = direct folders in download
    written = set()
    series_items = []
    for c in containers:
        series_items.append(folder_item(c))
        build_folder(c["id"], c["title"], written)
    if not series_items:
        series_items = [{"type": "default", "label": "Нет папок", "icon": "info", "action": "info:В папке download нет папок"}]
    write_json(os.path.join(TARGET, "data", "series.json"), list_page("Сериалы", "Сериалы", series_items))

    # TV test
    write_json(os.path.join(TARGET, "data", "tv.json"), list_page("ТВ", "ТВ (тест)", [
        {
            "label": "Тестовый канал (MUX)",
            "icon": "live-tv",
            "action": "video:https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8",
            "extensionLabel": "HLS тест",
        }
    ]))

    write_json(os.path.join(TARGET, "start.json"), {
        "name": "Кинозал",
        "version": "1.1.0",
        "parameter": f"menu:{BASE}/menu.json",
        "welcome": "none",
        "launcher": {"icon": "local-movies", "color": "msx-black-soft"},
    })
    write_json(os.path.join(TARGET, "data", "menu.json"), {
        "headline": "Кинозал",
        "style": "default",
        "menu": [
            {"icon": "movie", "label": "Фильмы", "data": f"{BASE}/movies.json"},
            {"icon": "folder", "label": "Сериалы", "data": f"{BASE}/series.json"},
            {"icon": "live-tv", "label": "ТВ", "data": f"{BASE}/tv.json"},
        ],
    })

    print(f"movies={len(movie_items)} series={len(series_items)} folder_files={len(written)}")

if __name__ == '__main__':
    main()
