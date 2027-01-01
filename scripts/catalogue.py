"""Render the public catalogue from the verified release index."""
from datetime import datetime
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote

TEMPLATE = Path(__file__).with_name("catalogue.html")
PALETTES = {
    "bywilfried/Prime-launcher": "#e1e7f5",
    "bywilfried/Horloge-Android": "#f1e5d7",
    "bywilfried/NotiFlow": "#ece3f5",
    "bywilfried/Spliit-Cloud-Companion": "#daeee5",
    "bywilfried/My-tasks": "#e5ebd7",
}
FRENCH = {
    "bywilfried/Prime-launcher": "Un lanceur Android personnalisable avec gestes, catégories, widgets et Prime Search.",
    "bywilfried/NotiFlow": "Gérez vos notifications avec des filtres, des plages horaires et la mise en veille.",
    "bywilfried/Spliit-Cloud-Companion": "Une application compagnon pour le service de dépenses partagées Spliit Cloud.",
}

def render_catalogue(apps, latest, index, url, fingerprint):
    def esc(value):
        return escape(str(value), quote=True)

    def translated(fr, en):
        return f'<span data-en="{esc(en)}">{esc(fr)}</span>'

    address = url + "?fingerprint=" + fingerprint
    cards = []
    for app in apps:
        record = latest[app["repo"]]
        metadata = index["packages"][record["package"]]["metadata"]
        icon = metadata["icon"]["en-US"]["name"]
        icon_url = "/fdroid/repo/" + quote(icon.lstrip("/"), safe="/=")
        lang = app.get("localized", {}).get("fr", {})
        name = translated(lang.get("name", app["name"]), app["name"])
        desc = translated(lang.get("description", FRENCH.get(app["repo"], app["description"])), app["description"])
        version = esc(record["versionName"])
        released = esc(record["publishedAt"])
        date = datetime.fromisoformat(record["publishedAt"].replace("Z", "+00:00")).date().isoformat()
        source = esc("https://github.com/" + app["repo"])
        release = source + "/releases/tag/" + quote(record["tag"], safe="")
        apk = "/fdroid/repo/" + quote(record["name"], safe="")
        size = f'{record["size"] / 1024 / 1024:.1f} '
        color = PALETTES.get(app["repo"], "#e7eddf")
        cards.append(f'''<article class="app">
<div class="visual" style="--pastel:{color}"><img src="{esc(icon_url)}" alt="" width="104" height="104" loading="lazy"><span class="version">v{version}</span></div>
<div class="appbody"><h3>{name}</h3><p class="desc">{desc}</p>
<div class="meta"><time datetime="{released}">{date}</time><span>·</span><span>{size}{translated("Mio","MiB")}</span></div>
<div class="actions"><a class="button" href="{esc(apk)}">{translated("Télécharger l’APK ↓","Download APK ↓")}</a><a class="button secondary" href="{esc(release)}">{translated("Release ↗","Release ↗")}</a></div>
<div class="links"><a class="textlink" href="{source}">{translated("Code source ↗","Source code ↗")}</a><a class="textlink" href="{source}/releases">{translated("Toutes les versions ↗","All releases ↗")}</a></div></div></article>''')
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        install=esc("https://fdroid.link/#" + address),
        address=esc(address), fingerprint=esc(fingerprint), count=len(cards),
        cards="\n".join(cards),
    )
