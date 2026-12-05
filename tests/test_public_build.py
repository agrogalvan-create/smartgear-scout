"""End-to-end smoke tests for the public build, with no external packages."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

class PublicBuildTests(unittest.TestCase):
    def test_production_sitemap_without_site_url_override(self):
        env = dict(os.environ)
        env.pop("SITE_URL", None)
        subprocess.run([sys.executable, str(ROOT / "scripts/build_site.py")],
                       cwd=ROOT, env=env, check=True, capture_output=True, text=True)
        tree = ET.parse(DIST / "sitemap.xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [node.text for node in tree.findall("s:url/s:loc", ns)]
        self.assertIn("https://smartgear-scout.pages.dev/", urls)
        self.assertIn("Sitemap: https://smartgear-scout.pages.dev/sitemap.xml",
                      (DIST / "robots.txt").read_text())

    def test_sitemap_regeneration_is_idempotent(self):
        env = dict(os.environ, SITE_URL="https://example.com/smartgear-scout")
        subprocess.run([sys.executable, str(ROOT / "scripts/build_site.py")],
                       cwd=ROOT, env=env, check=True, capture_output=True, text=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/generate_sitemap.py")],
                       cwd=ROOT, env=env, check=True, capture_output=True, text=True)
        robots = (DIST / "robots.txt").read_text(encoding="utf-8")
        self.assertEqual(robots.count("Sitemap:"), 1)
        self.assertIn("Sitemap: https://example.com/smartgear-scout/sitemap.xml", robots)
        for page in DIST.rglob("*.html"):
            if page.parent == DIST and page.name.startswith("google"):
                continue
            content = page.read_text(encoding="utf-8")
            self.assertEqual(content.count('rel="canonical"'), 1,
                             f"Duplicate canonical tag in {page.name}")
            expected = ("https://example.com/smartgear-scout/" if page == DIST / "index.html"
                        else "https://example.com/smartgear-scout/" + page.relative_to(DIST).as_posix())
            self.assertIn('<link rel="canonical" href="' + expected + '">', content)

    def test_invalid_site_urls_are_rejected(self):
        invalid = [
            "http://example.com",
            "https://user:password@example.com",
            "https://example.com/site/../other",
            "https://example.com/site?preview=1",
            "https://example.com/#fragment",
        ]
        for site_url in invalid:
            with self.subTest(site_url=site_url):
                env = dict(os.environ, SITE_URL=site_url)
                result = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/build_site.py")],
                    cwd=ROOT, env=env, capture_output=True, text=True,
                )
                self.assertNotEqual(result.returncode, 0, site_url)

    def test_public_output_and_sitemap(self):
        self._check_public_output_and_sitemap(irrigation_endpoint="")

    def test_public_output_and_sitemap_with_irrigation_review(self):
        self._check_public_output_and_sitemap(
            irrigation_endpoint="https://forms.example.invalid/irrigation"
        )

    def _check_public_output_and_sitemap(self, irrigation_endpoint):
        env = dict(
            os.environ,
            SITE_URL="https://example.com/smartgear-scout",
            IRRIGATION_FORM_ENDPOINT=irrigation_endpoint,
        )
        subprocess.run([sys.executable, str(ROOT / "scripts/build_site.py")],
                       cwd=ROOT, env=env, check=True, capture_output=True, text=True)
        self.assertEqual(
            (DIST / "irrigation-review.html").is_file(),
            bool(irrigation_endpoint),
            "Publish irrigation-review.html only when intake is configured",
        )
        self.assertTrue((DIST / "index.html").is_file())
        self.assertTrue((DIST / "disclosure.html").is_file())
        self.assertTrue((DIST / "about.html").is_file())
        self.assertTrue((DIST / "guides" / "index.html").is_file())
        self.assertTrue((DIST / "robots.txt").is_file())
        self.assertFalse((DIST / "research").exists())
        self.assertFalse((DIST / "scripts").exists())
        self.assertFalse((DIST / ".github").exists())
        self.assertFalse((DIST / "data").exists())
        self.assertFalse((DIST / "tests").exists())
        tree = ET.parse(DIST / "sitemap.xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [n.text for n in tree.findall("s:url/s:loc", ns)]
        self.assertIn("https://example.com/smartgear-scout/", urls)
        self.assertIn("https://example.com/smartgear-scout/about.html", urls)
        self.assertIn("https://example.com/smartgear-scout/guides/index.html", urls)
        self.assertIn("https://example.com/smartgear-scout/guides/sprinkler-zone-not-working.html", urls)
        self.assertIn("https://example.com/smartgear-scout/guides/drip-irrigation-filter-maintenance.html", urls)
        self.assertIn("https://example.com/smartgear-scout/guides/irrigation-backflow-prevention.html", urls)
        self.assertIn("https://example.com/smartgear-scout/guides/irrigation-rain-sensor-troubleshooting.html", urls)
        editorial_pages = [p for p in DIST.rglob("*.html")
                           if not (p.parent == DIST and p.name.startswith("google"))]
        self.assertEqual(len(urls), len(editorial_pages))
        self.assertTrue(all("/google" not in url for url in urls))
        self.assertEqual(len(urls), len(set(urls)), "Duplicate sitemap URLs")
        self.assertTrue(all(url.startswith("https://example.com/smartgear-scout/") for url in urls))
        expected_urls = {
            "https://example.com/smartgear-scout/" if p.name == "index.html" and p.parent == DIST
            else "https://example.com/smartgear-scout/" + p.relative_to(DIST).as_posix()
            for p in editorial_pages
        }
        for page in editorial_pages:
            html = page.read_text(encoding="utf-8")
            self.assertIn("<title>", html, f"Missing title: {page.name}")
            self.assertIn('name="description"', html,
                          f"Missing search description: {page.name}")
            if page.name != "disclosure.html":
                self.assertIn('href="../disclosure.html"' if page.parent != DIST
                              else 'href="disclosure.html"', html,
                              f"Missing affiliate disclosure link: {page.name}")
            url = ("https://example.com/smartgear-scout/" if page.name == "index.html" and page.parent == DIST
                   else "https://example.com/smartgear-scout/" + page.relative_to(DIST).as_posix())
            self.assertIn('<link rel="canonical" href="' + url + '">',
                          page.read_text(encoding="utf-8"))
        self.assertEqual(set(urls), expected_urls,
                         "Sitemap must match all published editorial HTML pages")
        for verification in ROOT.glob("google*.html"):
            self.assertTrue((DIST / verification.name).is_file(),
                            "Google verification must remain publicly accessible")
        robots = (DIST / "robots.txt").read_text()
        self.assertIn("Sitemap: https://example.com/smartgear-scout/sitemap.xml", robots)

if __name__ == "__main__":
    unittest.main()
