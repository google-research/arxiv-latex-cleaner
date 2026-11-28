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
"""Regression tests for TeX merging around literal code and comments."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import tex_cleaning


class MergeLiteralsTest(unittest.TestCase):

  def test_literal_block_does_not_merge_inputs(self):
    for environment in ('verbatim', 'verbatim*', 'lstlisting', 'minted'):
      with self.subTest(environment=environment):
        source = (
            '\\begin{' + environment + '}\n'
            '\\input{sample}\n'
            '\\end{' + environment + '}\n'
        )
        merged = set()
        self.assertEqual(
            tex_cleaning._merge_tex_files(
                'main.tex', {'main.tex': source, 'sample.tex': 'BODY\n'}, merged
            ),
            source,
        )
        self.assertEqual(merged, set())

  def test_inline_literal_and_comment_stay_unchanged(self):
    source = (
        '\\verb|\\input{sample}| and \\verb*+\\include{sample}+\n'
        '% \\input{sample}\n'
        '\\input{sample}\n'
    )
    self.assertEqual(
        tex_cleaning._merge_tex_files(
            'main.tex', {'main.tex': source, 'sample.tex': 'BODY\n'}
        ),
        source.removesuffix(
            '\\input{sample}\n'
        ) + 'BODY\n\n',
    )

  def test_escaped_backslash_does_not_start_input(self):
    source = '\\\\input{sample}\n'
    self.assertEqual(
        tex_cleaning._merge_tex_files(
            'main.tex', {'main.tex': source, 'sample.tex': 'BODY\n'}
        ),
        source,
    )

  def test_nested_file_keeps_literal_example(self):
    literal = '\\begin{verbatim}\n\\input{sample}\n\\end{verbatim}\n'
    merged = set()
    actual = tex_cleaning._merge_tex_files('main.tex', {
        'main.tex': '\\input{chapter}\n',
        'chapter.tex': literal + '\\input{sample}\n',
        'sample.tex': 'BODY\n',
    }, merged)
    self.assertIn(literal, actual)
    self.assertEqual(actual.count('BODY'), 1)
    self.assertEqual(merged, {'chapter.tex', 'sample.tex'})

  def test_cleaner_respects_custom_verbatim_environment(self):
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory) / 'paper'
      root.mkdir()
      literal = '\\begin{code}\n\\input{sample}\n\\end{code}\n'
      (root / 'main.tex').write_text(
          literal + '\\input{sample}\n', encoding='utf-8'
      )
      (root / 'sample.tex').write_text('BODY\n', encoding='utf-8')
      arxiv_latex_cleaner.run_arxiv_cleaner(cleaner_main.parse_arguments([
          str(root), '--merge_tex_files', '--verbatim_environments', 'code',
      ]))
      output = pathlib.Path(str(root) + '_arXiv')
      content = (output / 'main.tex').read_text()
      self.assertIn(literal, content)
      self.assertEqual(content.count('BODY'), 1)


if __name__ == '__main__':
  unittest.main()
