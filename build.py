# -*- coding: utf-8 -*-
import html, json, os, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from pathlib import Path

DLNA = "http://192.168.1.1:8200/ctl/ContentDir"
SMB_ROOT = r"\\192.168.1.1\download"
TARGET = r"C:\Users\Vitalii\Desktop\VPN\msx-host"
BASE = "https://OMentor.github.io/msx/data"
PLUGIN = "https://omentor.github.io/msx/plugin.html"
LOCAL = os.path.join(TARGET, "local")

SOAP = """<?xml version=\"1.0\" encoding=\"utf-8\"?>
<s:Envelope xmlns:s=\"http://schemas.xmlsoap.org/soap/envelope/\" s:encodingStyle=\"http://schemas.xmlsoap.org/soap/encoding/\">
  <s:Body>
    <u:Browse xmlns:u=\"urn:schemas-upnp-org:service:ContentDirectory:1\">
      <ObjectID>{oid}</ObjectID>
      <BrowseFlag>BrowseDirectChildren</BrowseFlag>
      <Filter>*</Filter>
      <StartingIndex>0</StartingIndex>
      <RequestedCount>2000</RequestedCount>
      <SortCriteria></SortCriteria>
    </u:Browse>
  </s:Body>
</s:Envelope>
"""
NS = {"d": "urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/", "dc": "http://purl.org/dc/elements/1.1/"}

VIDEO_EXTS = {'.mkv','.mp4','.avi','.mov','.ts','.m4v','.wmv','.mpg','.mpeg'}

def browse(oid):
    body = SOAP.format(oid=html.escape(oid)).encode("utf-8")
    req = urllib.request.Request(DLNA, data=body, headers={
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPACTION": '"urn:schemas-upnp-org:service:ContentDirectory:1#Browse"',
    })
    with urllib.request.urlopen(req, timeout=30) as res:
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

def collect_all_dlna():
    # browse broadly from known roots
    roots = ["2$15", "2$15$1", "1$4", "2$8"]
    todo = list(roots)
    seen_oids = set()
    all_items = []
    while todo:
        oid = todo.pop(0)
        if oid in seen_oids:
            continue
        seen_oids.add(oid)
        try:
            containers, items = browse(oid)
        except Exception as e:
            print("browse error", oid, e)
            continue
        for c in containers:
            todo.append(c["id"])
        all_items.extend(items)
    # dedupe by url
    by_url = {}
    for it in all_items:
        by_url[it['url']] = it
    return list(by_url.values())

import re

def clean_name(name):
    base = os.path.splitext(name)[0]
    s = re.sub(r'[._]+', ' ', base).strip()
    s = re.sub(r'\b(2160p|1080p|720p|480p|WEB[- ]?DL|WEBRip|HDRip|BDRip|HDR|DV|SDR|HEVC|H\.?264|H\.?265|x264|x265|AVC|DDP?\s?5[ .]?1|DD5[ .]?1|Atmos|TrueHD|AAC|MA|10bit|HDR10|Hybrid|AMZN|NF|ATVP|DoVi|P8|DVT|EniaHD|New-Team|scarfilm|ExKinoRay|scarabey\.org|Spartanec|RGzsRutracker|ELEKTRI4KA)\b', '', s, flags=re.I)
    s = re.sub(r'\[[^\]]*\]', '', s)
    s = re.sub(r'\(([^)]*)\)', lambda m: '' if re.search(r'2160p|1080p|720p|WEB|HDR|DV|BDRip|HDRip|x265|x264|HEVC', m.group(1), re.I) else m.group(0), s)
    s = re.sub(r'\s{2,}', ' ', s).strip(' -.')
    return s or base

def norm(s):
    return os.path.splitext(s)[0].strip().lower()

def human(size):
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return f"{int(value)} {unit}" if unit == "Б" else f"{value:.1f} {unit}".replace(".", ",")
        value /= 1024
    return str(size)

def safe_name(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:12]

def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")

def list_page(name, headline, items):
    return {
        "name": name,
        "type": "list",
        "headline": headline,
        "cache": False,
        "restore": True,
        "template": {"type": "control", "layout": "0,0,12,1", "color": "msx-black-soft", "icon": "movie", "progress": -1},
        "items": items,
    }

def file_item(name, url, size, image=None):
    item = {
        "label": clean_name(name),
        "icon": "movie",
        "action": "video:" + url,
        "extensionLabel": human(size),
        "playerLabel": clean_name(name),
        "properties": {
            "resume:key": "url",
            "trigger:90%": "shot:execute:video:request:interaction:markwatched@" + PLUGIN,
            "trigger:stop": "execute:video:request:interaction:progress@" + PLUGIN,
        },
    }
    if image:
        item["image"] = image
        item["imageFiller"] = "height-left"
    return item

def folder_item(name, rel_path):
    return {"label": name, "icon": "folder", "action": "content:request:interaction:folder:" + safe_name(rel_path) + "@" + PLUGIN, "extensionIcon": "msx-white-soft:chevron-right"}

def find_url(dlna_items, filename, size):
    # match by exact size first, then by normalized name
    base = os.path.splitext(filename)[0].lower()
    # exact size match
    size_matches = [it for it in dlna_items if it['size'] == size and size > 0]
    if len(size_matches) == 1:
        return size_matches[0]['url']
    # name match among size matches or all
    candidates = size_matches if size_matches else dlna_items
    for it in candidates:
        t = it['title'].lower()
        if t == base or t == filename.lower():
            return it['url']
    # loose contains
    for it in candidates:
        t = it['title'].lower()
        if base and (base in t or t in base):
            return it['url']
    return None

def build_dir(abs_path, rel_path, dlna_items):
    entries = []
    try:
        entries = list(os.scandir(abs_path))
    except Exception as e:
        print("scandir error", abs_path, e)
    dirs = sorted([e for e in entries if e.is_dir() and not e.name.startswith('_TRASH')], key=lambda e: e.name.lower())
    files = []
    for e in entries:
        if e.is_file():
            ext = os.path.splitext(e.name)[1].lower()
            if ext in VIDEO_EXTS:
                files.append(e)
    files.sort(key=lambda e: e.name.lower())

    items = []
    for d in dirs:
        child_rel = rel_path + "/" + d.name
        items.append(folder_item(d.name, child_rel))
        build_dir(d.path, child_rel, dlna_items)
    for f in files:
        try:
            size = f.stat().st_size
        except Exception:
            size = 0
        url = find_url(dlna_items, f.name, size)
        if url:
            items.append(file_item(f.name, url, size))
        else:
            # no DLNA url found - show but mark
            items.append({"label": f.name, "icon": "movie", "action": "info:Файл не найден в MiniDLNA (возможно не проиндексирован). Попробуйте обновить медиатеку на роутере.", "extensionLabel": human(size) + " !"})
    if not items:
        items = [{"type": "default", "label": "Пусто", "icon": "info", "action": "info:Папка пуста"}]
    write_json(os.path.join(TARGET, "data", "folders", safe_name(rel_path) + ".json"), list_page(os.path.basename(abs_path) or "Папка", os.path.basename(abs_path) or "Папка", items))
    return items

# --- Optional movie covers (last step; runs only if a local API key exists) ---
# Supported (local only, never commit/paste keys):
#   local/tmdb.key       -> TMDB API key (recommended if kinopoisk.dev is unavailable)
#   local/kinopoisk.key  -> kinopoisk.dev API key (legacy)
# Results are cached into msx-host/local/covers.json.
def load_covers():
    path = os.path.join(LOCAL, "covers.json")
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_covers(covers):
    os.makedirs(LOCAL, exist_ok=True)
    write_json(os.path.join(LOCAL, "covers.json"), covers)

def read_key(filename):
    path = os.path.join(LOCAL, filename)
    if os.path.exists(path):
        try:
            return open(path, encoding="utf-8").read().strip()
        except Exception:
            return ""
    return ""

def fetch_tmdb_cover(name, key):
    try:
        u = "https://api.themoviedb.org/3/search/multi?api_key=" + urllib.parse.quote(key) + "&language=ru-RU&query=" + urllib.parse.quote(name) + "&include_adult=false"
        req = urllib.request.Request(u, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        results = data.get("results") or []
        for it in results:
            poster = it.get("poster_path")
            if poster:
                return "https://image.tmdb.org/t/p/w500" + poster
    except Exception as e:
        print("cover lookup failed (tmdb):", name, e)
    return None

def fetch_kp_cover(name, key):
    try:
        u = "https://api.kinopoisk.dev/v1.2/movie/search?query=" + urllib.parse.quote(name)
        req = urllib.request.Request(u, headers={"X-API-KEY": key, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        docs = data.get("docs") or []
        if docs:
            poster = docs[0].get("poster") or {}
            return poster.get("url") or None
    except Exception as e:
        print("cover lookup failed (kinopoisk):", name, e)
    return None

def enrich_covers(items):
    covers = load_covers()
    tmdb_key = read_key("tmdb.key")
    kp_key = read_key("kinopoisk.key")
    provider = "tmdb" if tmdb_key else ("kinopoisk" if kp_key else "")
    changed = False
    for item in items:
        label = item.get("label")
        if not label:
            continue
        if label not in covers and provider:
            if provider == "tmdb":
                covers[label] = fetch_tmdb_cover(label, tmdb_key)
            else:
                covers[label] = fetch_kp_cover(label, kp_key)
            changed = True
        image = covers.get(label)
        if image:
            item["image"] = image
            item["imageFiller"] = "height-left"
    if changed:
        save_covers(covers)
    if provider:
        print("covers provider:", provider)
    print("covers:", sum(1 for i in items if i.get("image")), "of", len(items))

def main():
    print("collecting DLNA...")
    dlna_items = collect_all_dlna()
    print("dlna items", len(dlna_items))

    root = Path(SMB_ROOT)
    entries = list(os.scandir(root))
    dirs = sorted([e for e in entries if e.is_dir() and not e.name.startswith('_TRASH')], key=lambda e: e.name.lower())
    files = []
    for e in entries:
        if e.is_file():
            ext = os.path.splitext(e.name)[1].lower()
            if ext in VIDEO_EXTS:
                files.append(e)
    files.sort(key=lambda e: e.name.lower())

    # Movies = direct files in download
    movie_items = []
    missing_movies = []
    for f in files:
        try:
            size = f.stat().st_size
        except Exception:
            size = 0
        url = find_url(dlna_items, f.name, size)
        if url:
            movie_items.append(file_item(f.name, url, size))
        else:
            missing_movies.append(f.name)
            movie_items.append({"label": f.name, "icon": "movie", "action": "info:Файл не найден в MiniDLNA (возможно не проиндексирован). Попробуйте обновить медиатеку на роутере.", "extensionLabel": human(size) + " !"})

    # Series = direct folders
    series_items = []
    folder_count = 0
    for d in dirs:
        rel = d.name
        series_items.append(folder_item(d.name, rel))
        build_dir(d.path, rel, dlna_items)
        folder_count += 1

    enrich_covers(movie_items)  # no-op without local/kinopoisk.key
    write_json(os.path.join(TARGET, "data", "movies.json"), list_page("Фильмы", "Фильмы", movie_items or [{"type":"default","label":"Нет файлов","icon":"info","action":"info:Пусто"}]))
    write_json(os.path.join(TARGET, "data", "series.json"), list_page("Сериалы", "Сериалы", series_items or [{"type":"default","label":"Нет папок","icon":"info","action":"info:Пусто"}]))
    print("movies", len(movie_items), "missing", len(missing_movies))
    print("series folders", folder_count)
    for m in missing_movies:
        print("MISSING:", m)

if __name__ == '__main__':
    main()
