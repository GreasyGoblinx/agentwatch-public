"""Discover display titles without executing project code or changing project IDs."""
import html
import os
from pathlib import Path
import re
import time


def clean(value):
    value = " ".join(html.unescape(value).strip(' "\'').split())
    if not 1 < len(value) <= 70 or not any(c.isalpha() for c in value):
        return ""
    if re.search(r'[<>\\/@={}\[\]\x60]|(?i:\b(?:password|secret|token|api.key|readme|untitled|changelog)\b)|[\w-]{36,}',value):
        return ""
    if re.fullmatch(r"(?i)(?:my project|new project|game|project|project status|overview|getting started|sample project|(?:first|third)person(?:bp)?(?:template)?)",value):
        return ""
    return value


def read(folder, relative):
    path = folder/relative
    try:
        if not path.is_file() or not path.resolve().is_relative_to(folder):
            return ""
        with path.open("rb") as f:
            return f.read(16384).decode("utf-8-sig",errors="replace")
    except (OSError,RuntimeError):
        return ""


def field(text, pattern):
    hit = re.search(pattern,text,re.M|re.I)
    return clean(hit[1]) if hit else ""


def engine_title(folder):
    ini = read(folder,"Config/DefaultGame.ini")
    display = field(ini,r'^\s*ProjectDisplayedTitle\s*=\s*(?:NSLOCTEXT|LOCTEXT)\(.*?,\s*"([^"]+)"\s*\)')
    return (display or field(ini,r'^\s*ProjectDisplayedTitle\s*=\s*"([^"]+)"') or
            field(ini,r'^\s*ProjectName\s*=\s*(.+)$') or
            field(read(folder,"project.godot"),r'^\s*config/name\s*=\s*"([^"]+)"') or
            field(read(folder,"ProjectSettings/ProjectSettings.asset"),r'^\s*productName:\s*(.+)$'))


def discover(root):
    if not root.is_absolute() or str(root).startswith(("//","\\\\")):
        return ""
    try:
        root=root.resolve()
        if not root.is_dir() or root==root.parent:
            return ""
        title=engine_title(root)
        if title:
            return title
        # Check one level of engine projects, never crawl build trees.
        nested=set()
        with os.scandir(root) as entries:
            for i,entry in enumerate(entries):
                if i>=128:
                    break
                if entry.name.startswith(".") or entry.name.lower() in {
                    "build","saved","intermediate","node_modules","library","binaries","dist","vendor"}:
                    continue
                if not entry.is_dir(follow_symlinks=False):
                    continue
                child=Path(entry.path).resolve()
                if child.parent==root:
                    name=engine_title(child)
                    if name:
                        nested.add(name)
        if len(nested)==1:
            return nested.pop()
        # Browser games and collections may have no engine manifest.
        page=read(root,"index.html")
        doc=read(root,"README.md")
        heading=field(doc,r'^#\s+([^\r\n]+)')
        browser=field(page,r'<title[^>]*>\s*([^<\r\n]+)</title>')
        if browser and re.search(r'\b(?:games?|arcade|phaser|gameplay)\b',browser+" "+doc[:500]+" "+page[:2048],re.I):
            if heading and re.split(r'\s+[—–•|:-]\s+',browser)[0].casefold()==heading.casefold():
                return heading
            if re.search(r'\b(?:arcade|browser games?)\b',browser,re.I):
                return clean(re.split(r'\s+[—–•|:-]\s+',browser)[0])
            if re.search(r'<canvas\b|phaser\b',page,re.I):
                return browser
        if heading and (any(root.glob("*.uproject")) or re.search(r'\b(?:gameplay|video game|browser game|unreal engine|godot|game prototype)\b',doc[:500],re.I)):
            return heading
    except (OSError,RuntimeError,ValueError):
        pass
    return ""


class TitleCache:
    def __init__(self, interval=3600):
        self.interval=interval
        self.entries={}

    def labels(self, roots):
        now=time.monotonic()
        candidates={}
        for path,project in roots.items():
            if path not in self.entries or now>=self.entries[path][0]:
                self.entries[path]=(now+self.interval,discover(Path(path)))
            title=self.entries[path][1]
            if title:
                candidates.setdefault(project,set()).add(title)
        self.entries={path:self.entries[path] for path in roots}
        labels={}
        for name,options in candidates.items():
            if len(options)==1:
                title=options.pop()
                if "".join(title.casefold().split())!="".join(name.casefold().split()):
                    labels[name]=title
        return labels
