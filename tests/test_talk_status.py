import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import markdown

from speaking.talks import talks_macros


class MacroEnvironment:
    def macro(self, function):
        setattr(self, function.__name__, function)
        return function


class TalkStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.talks = self.root / "talks"
        self.workshops = self.root / "workshops"
        self.talks.mkdir()
        self.workshops.mkdir()
        self.categories = self.root / "categories.yml"
        self.categories.write_text("- name: Testing\n  tags: [testing]\n", encoding="utf-8")
        self.workshop_categories = self.root / "workshop-categories.yml"
        self.workshop_categories.write_text(
            "- name: Testing\n  tags: [testing]\n", encoding="utf-8"
        )
        for name, value in (
            ("TALKS_DIR", self.talks),
            ("WORKSHOPS_DIR", self.workshops),
            ("CATEGORIES_FILE", self.categories),
            ("WORKSHOP_CATEGORIES_FILE", self.workshop_categories),
        ):
            patcher = patch.object(talks_macros, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.env = MacroEnvironment()
        self.env.conf = {
            "site_url": "https://example.com/site/",
            "docs_dir": str(self.root),
            "plugins": {},
        }
        talks_macros.define_env(self.env)

    def write_item(self, directory, filename, title, status=None, tag="testing"):
        status_line = f"status: {status}\n" if status is not None else ""
        (directory / f"{filename}.md").write_text(
            f"---\ntitle: {title}\ntag: [{tag}]\n{status_line}---\nAbstract\n",
            encoding="utf-8",
        )

    def test_talk_statuses_and_category_tag_cloud(self):
        self.write_item(self.talks, "normal", "A normal")
        self.write_item(self.talks, "highlight", "Z highlight", "highlighted")
        self.write_item(self.talks, "collapsed", "B collapsed", "collapsed", "other")
        self.write_item(self.talks, "hidden", "Hidden talk", "hidden", "secret")
        output = self.env.talks_list()
        self.assertNotIn("Hidden talk", output)
        self.assertNotIn('data-tag="secret"', output)
        self.assertLess(output.index("Z highlight"), output.index("A normal"))
        self.assertIn('class="talk-item talk-item--highlighted"', output)
        self.assertIn('data-collapsed="true"', output)
        self.assertIn('aria-expanded="false">More talks</button>', output)
        self.assertIn("## Other talks", output)
        rendered = markdown.markdown(output)
        self.assertIn('</ul>\n<p class="talk-more" hidden>', rendered)

    def test_workshops_use_same_statuses(self):
        self.write_item(self.workshops, "normal", "Normal workshop", "normal")
        self.write_item(self.workshops, "collapsed", "Collapsed workshop", "collapsed")
        self.write_item(self.workshops, "hidden", "Hidden workshop", "hidden")
        output = self.env.workshops_list()
        self.assertIn("Normal workshop", output)
        self.assertIn("Collapsed workshop", output)
        self.assertNotIn("Hidden workshop", output)
        self.assertIn("More talks", output)

    def test_workshop_categories_priority_fallback_and_status(self):
        self.workshop_categories.write_text(
            "- name: First\n  tags: [testing]\n"
            "- name: Priority\n  tags: [testing]\n  match_priority: 1\n"
            "- name: Empty\n  tags: [unused]\n",
            encoding="utf-8",
        )
        self.write_item(self.workshops, "normal", "Normal")
        self.write_item(self.workshops, "highlight", "Highlighted", "highlighted")
        self.write_item(self.workshops, "collapsed", "Collapsed", "collapsed")
        self.write_item(self.workshops, "hidden", "Hidden", "hidden")
        self.write_item(self.workshops, "other", "Other", tag="unmatched")
        output = self.env.workshops_list()
        self.assertIn("## Priority", output)
        self.assertNotIn("## First", output)
        self.assertNotIn("## Empty", output)
        self.assertIn("## Other workshops", output)
        self.assertLess(output.index("Highlighted"), output.index("Normal"))
        self.assertLess(output.index("Normal"), output.index("Collapsed"))
        self.assertLess(output.index("Collapsed"), output.index("## Other workshops"))
        self.assertNotIn("Hidden", output)
        self.assertEqual(output.count('class="talk-list"'), 2)
        rendered = markdown.markdown(output)
        self.assertIn('<h2>Priority</h2>', rendered)
        self.assertIn('</ul>\n<p class="talk-more" hidden>', rendered)

    def test_equal_priority_uses_category_order(self):
        self.workshop_categories.write_text(
            "- name: First\n  tags: [testing]\n"
            "- name: Second\n  tags: [testing]\n",
            encoding="utf-8",
        )
        self.write_item(self.workshops, "item", "Workshop")
        output = self.env.workshops_list()
        self.assertIn("## First", output)
        self.assertNotIn("## Second", output)

    def test_list_header_level_defaults_to_two_and_can_be_configured(self):
        self.categories.write_text(
            "- name: Default level\n  tags: [testing]\n"
            "- name: Custom level\n  tags: [custom]\n",
            encoding="utf-8",
        )
        self.write_item(self.talks, "first", "First", tag="testing")
        self.write_item(self.talks, "second", "Second", tag="custom")
        default_output = self.env.talks_list()
        custom_output = self.env.talks_list(header_level=3)
        self.assertIn("## Default level", default_output)
        self.assertIn("## Custom level", default_output)
        self.assertIn("### Default level", custom_output)
        self.assertIn("### Custom level", custom_output)

    def test_invalid_list_header_level_fails(self):
        for value in (0, 7, "3", True):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "header_level must be an integer from 1 to 6"):
                    self.env.talks_list(header_level=value)

    def test_workshops_accept_list_header_level(self):
        self.workshop_categories.write_text(
            "- name: First\n  tags: [testing]\n"
            "- name: Second\n  tags: [other]\n",
            encoding="utf-8",
        )
        self.write_item(self.workshops, "first", "First workshop", tag="testing")
        self.write_item(self.workshops, "second", "Second workshop", tag="other")
        output = self.env.workshops_list(header_level=4)
        self.assertIn("#### First", output)
        self.assertIn("#### Second", output)

    def test_invalid_status_fails_with_path(self):
        self.write_item(self.talks, "invalid", "Invalid", "colapsed")
        with self.assertRaisesRegex(ValueError, "invalid.md: invalid talk status 'colapsed'"):
            self.env.talks_list()

    def test_listing_item_links_use_site_root_for_talks_and_workshops(self):
        nested = self.talks / "nested folder"
        nested.mkdir()
        self.write_item(nested, "my talk", "Talk")
        self.write_item(self.workshops, "workshop", "Workshop")
        talk = self.talks / "nested folder" / "my talk.md"
        talk.write_text(talk.read_text(encoding="utf-8").replace(
            "tag: [testing]", "tag: [testing]\nspeakerdeckId: deck"
        ), encoding="utf-8")
        for output, url, count in (
            (self.env.talks_list(), "/site/talks/nested%20folder/my%20talk/", 4),
            (self.env.workshops_list(), "/site/workshops/workshop/", 2),
        ):
            self.assertEqual(output.count(f'href="{url}"'), count)

    def test_localized_listing_item_links_include_language_prefix(self):
        self.env.conf["plugins"]["i18n"] = SimpleNamespace(
            current_language="fr", default_language="en",
        )
        self.write_item(self.talks, "item", "Talk")
        self.assertIn('href="/site/fr/talks/item/"', self.env.talks_list())

    def test_listing_links_do_not_require_site_url(self):
        self.env.conf["site_url"] = None
        self.write_item(self.talks, "item", "Talk")
        self.assertIn('href="/talks/item/"', self.env.talks_list())

    def test_no_more_button_when_nothing_collapsed(self):
        self.write_item(self.talks, "normal", "Normal")
        self.assertNotIn("talk-more-toggle", self.env.talks_list())

    def test_custom_image_takes_precedence_in_list_and_dialog(self):
        self.write_item(self.talks, "item", "Talk")
        path = self.talks / "item.md"
        image = 'https://example.com/image.jpg?a=1&b=2'
        output = talks_macros._render_item(
            path, {"title": "Talk", "speakerdeckId": "deck", "speakerdeckSlide": 2, "ogImage": image}, self.talks
        )
        self.assertEqual(output.count('src="https://example.com/image.jpg?a=1&amp;b=2"'), 2)
        self.assertNotIn("files.speakerdeck.com", output)
        self.assertIn("has-thumb", output)

    def test_images_fallback_to_first_speakerdeck_slide_or_none(self):
        self.write_item(self.workshops, "item", "Workshop")
        path = self.workshops / "item.md"
        output = talks_macros._render_item(
            path, {"title": "Workshop", "speakerdeckId": ["first", "second"]}, self.workshops
        )
        self.assertEqual(output.count("https://files.speakerdeck.com/presentations/first/slide_0.jpg"), 2)
        self.assertNotIn("second/slide_0.jpg", output)
        output = talks_macros._render_item(path, {"title": "Workshop"}, self.workshops)
        self.assertNotIn("has-thumb", output)
        self.assertNotIn("talk-dialog-image", output)

    def test_custom_image_without_speakerdeck(self):
        self.write_item(self.workshops, "item", "Workshop")
        output = talks_macros._render_item(
            self.workshops / "item.md",
            {"title": "Workshop", "ogImage": "https://example.com/image.png"},
            self.workshops,
        )
        self.assertIn("has-thumb", output)
        self.assertEqual(output.count('src="https://example.com/image.png"'), 2)

    def test_selected_slide_in_list_and_dialog(self):
        self.write_item(self.talks, "item", "Talk")
        path = self.talks / "item.md"
        output = talks_macros._render_item(
            path, {"title": "Talk", "speakerdeckId": ["first", "second"], "headerImage": {"speakerdeckSlide": 2}}, self.talks
        )
        self.assertEqual(output.count("https://files.speakerdeck.com/presentations/first/slide_1.jpg"), 2)

    def test_header_image_path_overrides_legacy_and_slide(self):
        self.write_item(self.talks, "item", "Talk")
        output = talks_macros._render_item(
            self.talks / "item.md",
            {"title": "Talk", "speakerdeckId": "deck", "ogImage": "https://example.com/old.png",
             "headerImage": {"path": "/images/new.png", "speakerdeckSlide": 2}},
            self.talks, "https://example.com/site/",
        )
        self.assertEqual(output.count('src="https://example.com/site/images/new.png"'), 2)
        self.assertNotIn("old.png", output)
        self.assertNotIn("files.speakerdeck.com", output)

    def test_header_image_path_uses_site_url_in_workshop_listing(self):
        (self.workshops / "item.md").write_text(
            "---\ntitle: Workshop\nheaderImage:\n  path: images/custom.png\n---\nAbstract\n",
            encoding="utf-8",
        )
        output = self.env.workshops_list()
        self.assertEqual(output.count('src="https://example.com/site/images/custom.png"'), 2)

    def test_invalid_speakerdeck_slide_fails(self):
        self.write_item(self.talks, "item", "Talk")
        path = self.talks / "item.md"
        for value in (0, -1, "2", True, None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, r"item.md: headerImage\.speakerdeckSlide must be a positive integer"):
                    talks_macros._render_item(
                        path, {"title": "Talk", "speakerdeckId": "deck", "headerImage": {"speakerdeckSlide": value}}, self.talks
                    )


if __name__ == "__main__":
    unittest.main()
