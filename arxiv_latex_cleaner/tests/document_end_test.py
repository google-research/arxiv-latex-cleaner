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
"""Regression tests for literal end-document markers in TeX files."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import file_ops


class DocumentEndTest(unittest.TestCase):

  def _assert_retained(self, body, environments=()):
    lines = (
        '\\begin{document}\n' + body
        + 'Body after the example.\n\\end{document}\n'
        + 'Unpublished material.\n'
    ).splitlines(keepends=True)
    kwargs = {'verbatim_environments': environments} if environments else {}
    self.assertEqual(
        file_ops._strip_tex_contents(lines, r'\end{document}', **kwargs),
        lines[:-1],
    )

  def test_literal_marker_inside_verbatim_environment(self):
    for name in ('verbatim', 'verbatim*', 'Verbatim', 'lstlisting', 'minted'):
      with self.subTest(environment=name):
        self._assert_retained(
            '\\begin{' + name + '}\n'
            '\\end{document}\n'
            '\\end{' + name + '}\n'
        )

  def test_literal_marker_inside_inline_verbatim(self):
    self._assert_retained('\\verb|\\end{document}|\n')
    self._assert_retained('\\verb*|\\end{document}|\n')

  def test_commented_marker_and_escaped_control_symbol(self):
    self._assert_retained('% \\end{document}\n')
    self._assert_retained('\\\\end{document}\n')

  def test_escaped_percent_before_real_end_document(self):
    lines = [
        '\\begin{document}\n',
        '100\\% \\end{document}\n',
        'Unpublished material.\n',
    ]
    self.assertEqual(
        file_ops._strip_tex_contents(lines, r'\end{document}'), lines[:2]
    )

  def test_custom_literal_environment_is_respected(self):
    self._assert_retained(
        '\\begin{code}\n\\end{document}\n\\end{code}\n', ['code']
    )

  def test_full_cleaner_keeps_document_after_literal_example(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = pathlib.Path(tmp) / 'paper'
      root.mkdir()
      (root / 'main.tex').write_text(
          '\\documentclass{article}\n'
          '\\begin{document}\n'
          '\\begin{code}\n'
          '\\end{document}\n'
          '\\end{code}\n'
          'Published text.\n'
          '\\end{document}\n'
          'Unpublished material.\n',
          encoding='utf-8',
      )
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments(
              [str(root), '--verbatim_environments', 'code']
          )
      )
      output = (pathlib.Path(str(root) + '_arXiv') / 'main.tex').read_text()
      self.assertIn('Published text.', output)
      self.assertIn('\\end{code}', output)
      self.assertNotIn('Unpublished material.', output)

  def test_no_real_marker_keeps_all_lines(self):
    lines = ['\\verb|\\end{document}|\n', 'More text.\n']
    self.assertEqual(
        file_ops._strip_tex_contents(lines, r'\end{document}'), lines
    )


if __name__ == '__main__':
  unittest.main()
