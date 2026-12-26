from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from game_titles import TitleCache, discover


class GameTitleTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def write(self,name,text):
        path=self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text,encoding="utf8")

    def test_refresh_without_restart(self):
        cache=TitleCache()
        roots={str(self.root):"Demo"}
        with patch("game_titles.time.monotonic",side_effect=[0,1,3601,3602,7203]):
            self.assertEqual(cache.labels({}),{})
            self.write("UE/Config/DefaultGame.ini",'ProjectName=Old\nProjectDisplayedTitle=NSLOCTEXT("Game","Title","Snow")')
            self.assertEqual(cache.labels(roots),{"Demo":"Snow"})
            self.write("UE/Config/DefaultGame.ini","ProjectName=Sun")
            self.assertEqual(cache.labels(roots),{"Demo":"Sun"})
            self.assertEqual(cache.labels({str(self.root):"Sun"}),{})
            self.write("UE/Config/DefaultGame.ini","")
            self.assertEqual(cache.labels(roots),{})

    def test_nested_engines_and_ambiguous_roots(self):
        self.write("a/project.godot",'config/name="Winter"')
        self.assertEqual(discover(self.root),"Winter")
        self.write("b/ProjectSettings/ProjectSettings.asset","  productName: Winter")
        self.assertEqual(discover(self.root),"Winter")
        self.write("a/project.godot",'config/name="Other"')
        self.assertEqual(discover(self.root),"")

    def test_browser_collection_and_non_game(self):
        self.write("index.html","<title>Night &amp; Day — Eight browser games</title>")
        self.write("README.md","# Night & Day")
        self.assertEqual(discover(self.root),"Night & Day")
        self.write("index.html","<title>Notes</title>")
        self.write("README.md","# Notes\nPersonal dashboard")
        self.assertEqual(discover(self.root),"")

    def test_no_arbitrary_text(self):
        self.write("Config/DefaultGame.ini","ProjectName=https://example.invalid\n")
        self.assertEqual(discover(self.root),"")
