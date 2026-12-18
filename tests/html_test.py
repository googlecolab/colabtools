# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import re
import unittest
from unittest import mock

from google.colab import html
from google.colab.html import _html
import IPython


class HtmlElementTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    utils_url_patcher = mock.patch.object(
        _html,
        '_utils_url',
        return_value='https://localhost:12345/fake_html.js',
    )
    utils_url_patcher.start()
    self.addCleanup(utils_url_patcher.stop)

    ip_patcher = mock.patch.object(IPython, 'get_ipython', autospec=True)
    get_ipython = ip_patcher.start()
    self.addCleanup(ip_patcher.stop)
    get_ipython.return_value = IPython.InteractiveShell()

  def _extract_script_body(self, rendered_html):
    match = re.search(r'<script>(.*)</script>', rendered_html, flags=re.DOTALL)
    self.assertIsNotNone(
        match, f'Expected inline <script> in {rendered_html!r}'
    )
    return match.group(1)

  def _extract_create_element_config(self, rendered_html):
    script_body = self._extract_script_body(rendered_html)
    match = re.search(
        r'window\.google\.colab\.html\._createElement\((\{.*\})\);',
        script_body,
        flags=re.DOTALL,
    )
    self.assertIsNotNone(
        match, f'Expected _createElement call in {script_body!r}'
    )
    return json.loads(match.group(1))

  def test_attribute_script_close_tag_is_escaped(self):
    payload = '</script><img src=x onerror=alert(1)><script>'
    el = html.Element('div', attributes={'data-label': payload})
    rendered = el._repr_html_()  # pylint: disable=protected-access

    # Only the single template <script>...</script> block should exist.
    self.assertEqual(rendered.lower().count('</script'), 1)
    script_body = self._extract_script_body(rendered)
    self.assertNotIn('</script', script_body.lower())
    self.assertNotIn('<img', script_body.lower())
    self.assertEqual(
        self._extract_create_element_config(rendered)['attributes'][
            'data-label'
        ],
        payload,
    )

  def test_case_whitespace_and_comment_sequences_are_escaped(self):
    cases = [
        '</SCRIPT>',
        '</ScRiPt\t>',
        '<!-- comment -->',
        'a < b & c > d',
        r'\<script\>',
        '$config & $tag',
        'unicode \u2028 \u2029 <tag>',
    ]
    for value in cases:
      with self.subTest(value=value):
        el = html.Element(
            'div',
            attributes={'data-k': value, value: 'v'},
            properties={'prop': value},
        )
        rendered = el._repr_html_()  # pylint: disable=protected-access
        self.assertEqual(rendered.lower().count('</script'), 1)
        script_body = self._extract_script_body(rendered)
        self.assertNotIn('</script', script_body.lower())
        self.assertNotIn('<!--', script_body)
        self.assertNotIn('-->', script_body)
        config = self._extract_create_element_config(rendered)
        self.assertEqual(config['attributes']['data-k'], value)
        self.assertEqual(config['attributes'][value], 'v')
        self.assertEqual(config['properties']['prop'], value)

  def test_nested_element_and_text_children_are_escaped(self):
    parent = html.Element('div')
    payload = '</script><img src=x onerror=alert(1)><script>'
    child = html.Element('span', attributes={'data-nested': payload})
    parent.append_child(child)
    parent.append_child(payload)

    rendered = parent._repr_html_()  # pylint: disable=protected-access
    # Exactly two <script> blocks: one for child, one for parent.
    self.assertEqual(rendered.lower().count('</script'), 2)
    self.assertNotIn('<img src=x', rendered)
    self.assertIn('&lt;/script&gt;', rendered)


if __name__ == '__main__':
  unittest.main()
