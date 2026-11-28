# Copyright 2026 Google LLC.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Tests for literal filenames in source and support-file matching."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import file_ops


class LiteralFilenameTest(unittest.TestCase):

  def test_strict_reference_treats_regex_metacharacters_literally(self):
    for filename in ('data/part(1).csv', 'data/a+b.csv', 'data/a[1].csv',
                     'data/a[.csv'):
      with self.subTest(filename=filename):
        self.assertIsNotNone(
            file_ops._search_reference(filename, '{' + filename + '}', True)
        )

  def test_strict_reference_does_not_match_regex_interpretation(self):
    self.assertIsNone(
        file_ops._search_reference('data/a[1].csv', '{data/a1.csv}', True)
    )

  def test_referenced_source_with_literal_parentheses_is_preserved(self):
    self._run_project('sections/part(1).tex')

  def test_source_with_unmatched_bracket_does_not_crash(self):
    self._run_project('sections/part[.tex')

  def _run_project(self, filename):
    with tempfile.TemporaryDirectory() as tmp:
      root = pathlib.Path(tmp) / 'paper'
      root.mkdir()
      (root / 'sections').mkdir()
      (root / filename).write_text('Referenced content\n', encoding='utf-8')
      (root / 'main.tex').write_text(
          '\\input{' + filename + '}\n', encoding='utf-8'
      )
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments([str(root)])
      )
      output = pathlib.Path(str(root) + '_arXiv')
      self.assertTrue((output / filename).is_file())

  def test_referenced_support_file_with_literal_brackets_is_preserved(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = pathlib.Path(tmp) / 'paper'
      root.mkdir()
      (root / 'data').mkdir()
      (root / 'data/a[1].csv').write_text('correct data\n', encoding='utf-8')
      (root / 'data/a1.csv').write_text('unrelated data\n', encoding='utf-8')
      (root / 'main.tex').write_text(
          '\\input{data/a[1].csv}\n', encoding='utf-8'
      )
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments([str(root)])
      )
      output = pathlib.Path(str(root) + '_arXiv')
      self.assertEqual(
          (output / 'data/a[1].csv').read_text(), 'correct data\n'
      )
      self.assertFalse((output / 'data/a1.csv').exists())


if __name__ == '__main__':
  unittest.main()
