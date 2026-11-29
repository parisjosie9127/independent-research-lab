import hashlib, json, re, sys
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
root=Path("src").resolve()
required=json.loads(Path("tests/baseline-paths.json").read_text())
errors=[]
for name in required:
    if not Path(name).is_file(): errors.append("Missing baseline path: "+name)
class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links=[]
    def handle_starttag(self, tag, attrs):
        for key,value in attrs:
            if key in ("href","src") and value: self.links.append(value)
for p in root.rglob("*.html"):
    parser=Links(); parser.feed(p.read_text(encoding="utf-8"))
    for link in parser.links:
        u=urlsplit(link)
        if u.scheme or u.netloc or not u.path: continue
        target=(root/unquote(u.path.lstrip("/")) if u.path.startswith("/") else p.parent/unquote(u.path)).resolve()
        if not target.is_relative_to(root): errors.append(f"{p}: outside site: {link}"); continue
        if target.is_dir(): target=target/"index.html"
        if not target.is_file(): errors.append(f"{p.relative_to(root)}: missing {link}")
hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}
print(json.dumps(hashes,indent=2))
if errors: print("\n".join(errors),file=sys.stderr); sys.exit(1)
print("Site checks passed")
