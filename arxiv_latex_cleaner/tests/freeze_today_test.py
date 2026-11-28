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
"""Tests for freezing the document-start date."""

from pathlib import Path
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner as cleaner
from arxiv_latex_cleaner import tex_cleaning


class FreezeTodayTest(unittest.TestCase):

  def test_document_start_hook(self):
    source = (
        '\\documentclass{article}\n'
        '\\date{\\today}\n'
        '\\begin{document}\n'
        '\\maketitle\n'
        '\\today\n'
        '\\end{document}\n'
    )
    expected = source.replace(
        r'\begin{document}',
        '\\AtBeginDocument{\\renewcommand{\\today}{28 November 2026}}\n'
        '\\begin{document}',
        1,
    )
    self.assertEqual(tex_cleaning._freeze_today(source, '28 November 2026'),
                     expected)

  def test_skip_literal_document_markers(self):
    prefix = (
        '% \\begin{document}\n'
        '\\begin{verbatim}\n\\begin{document}\n\\end{verbatim}\n'
        '\\verb|\\begin{document}|\n'
        '\\\\begin{document}\n'
    )
    source = prefix + '\\begin{document}\n'
    result = tex_cleaning._freeze_today(source, 'fixed')
    self.assertEqual(
        result,
        prefix + '\\AtBeginDocument{\\renewcommand{\\today}{fixed}}\n'
        '\\begin{document}\n',
    )

  def test_no_date_or_document(self):
    source = '\\begin{document}\n\\today\n'
    self.assertEqual(tex_cleaning._freeze_today(source, None), source)
    self.assertEqual(tex_cleaning._freeze_today(r'\today', 'fixed'), r'\today')

  def test_cli_and_cleaner(self):
    with tempfile.TemporaryDirectory() as temp:
      root = Path(temp) / 'paper'
      root.mkdir()
      (root / 'main.tex').write_text(
          '\\documentclass{article}\n\\begin{document}\n'
          '\\today\n\\end{document}\n',
          encoding='utf-8',
      )
      args = cleaner_main.parse_arguments(
          [str(root), '--freeze_today', '28 November 2026']
      )
      cleaner.run_arxiv_cleaner(args)
      output = (Path(str(root) + '_arXiv') / 'main.tex').read_text()
      self.assertIn(
          r'\AtBeginDocument{\renewcommand{\today}{28 November 2026}}',
          output,
      )
      self.assertIn('\\today\n', output)


if __name__ == '__main__':
  unittest.main()
