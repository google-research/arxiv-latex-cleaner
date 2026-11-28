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
"""Tests for accepting TrackChanges edits in cleaned LaTeX sources."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import tex_cleaning


class TrackChangesTest(unittest.TestCase):

  def test_accept_all_five_commands(self):
    source = (
        r'A \note[ed]{comment} \annote[ed]{text}{comment} '
        r'\add[ed]{added} \remove[ed]{removed} '
        r'\change[ed]{old}{new} Z'
    )
    self.assertEqual(
        tex_cleaning._accept_trackchanges(source), 'A  text added  new Z'
    )

  def test_nested_commands_and_escaped_braces(self):
    source = (
        r'\change{old}{\add[ed]{\emph{new \{text\}}} '
        r'\annote{here}{ignore \remove{this}}}'
    )
    self.assertEqual(
        tex_cleaning._accept_trackchanges(source), r'\emph{new \{text\}} here'
    )

  def test_whitespace_and_multiline_arguments(self):
    source = 'A \\change [ed]\n {old}\n {new} B\n'
    self.assertEqual(tex_cleaning._accept_trackchanges(source), 'A new B\n')

  def test_removing_standalone_note_does_not_create_paragraph(self):
    source = 'First line\n\\note{comment}\nSecond line\n'
    self.assertEqual(
        tex_cleaning._accept_trackchanges(source), 'First line\n%\nSecond line\n'
    )

  def test_keep_text_does_not_create_paragraph_in_caption(self):
    source = '\\caption{\n  \\add{\n    new text\n  }\n}\n'
    self.assertEqual(
        tex_cleaning._accept_trackchanges(source), '\\caption{\n  new text\n}\n'
    )

  def test_literal_examples_and_unrelated_commands_are_unchanged(self):
    source = (
        '% \\change{old}{new}\n'
        '\\begin{verbatim}\n\\add{literal}\n\\end{verbatim}\n'
        '\\begin{mycode}\n\\remove{literal}\n\\end{mycode}\n'
        '\\verb|\\note{literal}| \\address{unchanged}\n'
        '\\\\add{not a command}\n'
    )
    self.assertEqual(
        tex_cleaning._accept_trackchanges(source, ['mycode']), source
    )

  def test_incomplete_commands_are_unchanged(self):
    source = r'A \change{old} \add{unfinished'
    self.assertEqual(tex_cleaning._accept_trackchanges(source), source)

  def test_opt_in_cleaner(self):
    with tempfile.TemporaryDirectory() as temp:
      root = pathlib.Path(temp) / 'paper'
      root.mkdir()
      (root / 'main.tex').write_text(
          '\\documentclass{article}\n\\usepackage{trackchanges}\n'
          '\\begin{document}\nA \\change[ed]{old}{new}.\n'
          '\\end{document}\n',
          encoding='utf-8',
      )
      output = pathlib.Path(str(root) + '_arXiv') / 'main.tex'
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments([str(root)])
      )
      self.assertIn(r'\change[ed]{old}{new}', output.read_text())
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments([str(root), '--accept_trackchanges'])
      )
      self.assertIn('A new.', output.read_text())
      self.assertNotIn(r'\change', output.read_text())


if __name__ == '__main__':
  unittest.main()
