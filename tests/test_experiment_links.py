"""Exercise navigation and the data sources behind the Swarmite pages."""
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
WORKBENCH = EXP / "swarmite-exp001/index.html"
OBSERVATORY = EXP / "swarmite-exp002/index.html"


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            self.ids.add(attributes["id"])
        if tag == "a":
            self.links.add(attributes["href"])


class ExperimentLinks(unittest.TestCase):
    def test_navigation_and_references(self):
        for page, peer in [(WORKBENCH, OBSERVATORY), (OBSERVATORY, WORKBENCH)]:
            parser = LinkParser()
            parser.feed(page.read_text(encoding="utf-8"))
            targets = set()
            for href in parser.links:
                with self.subTest(page=page, href=href):
                    if href.startswith("#"):
                        self.assertIn(href[1:], parser.ids)
                    else:
                        target = (page.parent / href).resolve()
                        self.assertTrue(target.is_relative_to(ROOT) and target.is_file())
                        targets.add(target)
            self.assertIn(ROOT / "index.html", targets)
            self.assertIn(peer, targets)

    def test_queue_sources_and_separate_milestones(self):
        data = json.loads((EXP / "swarmite-queue/QUEUE.json").read_text(encoding="utf-8"))
        queue = {item["id"]: item for item in data["queue"]}
        for item in queue.values():
            for field in ("protocol", "runner", "result_artifact"):
                path = item.get(field)
                if path:
                    with self.subTest(item=item["id"], field=field):
                        self.assertRegex(path, r"^experiments/swarmite-exp002/[\w.-]+\.(md|py|json)$")
                        self.assertTrue((ROOT / path).is_file())

        # S8 and S9 have standalone confirmation files in place of inline summaries.
        html = OBSERVATORY.read_text(encoding="utf-8")
        match = re.search(r"const separateSummaries\s*=\s*(\{.*?\});", html, re.S)
        self.assertIsNotNone(match)
        summaries = json.loads(match[1])
        for item_id in ("EXP-002S8", "EXP-002S9"):
            source = ROOT / queue[item_id]["result_artifact"]
            recorded = json.loads(source.read_text(encoding="utf-8"))["summary"]
            fields = ("n", "mean_edge_delta", "bootstrap95_edge_delta", "wins")
            self.assertEqual(summaries[item_id], {field: recorded[field] for field in fields})
