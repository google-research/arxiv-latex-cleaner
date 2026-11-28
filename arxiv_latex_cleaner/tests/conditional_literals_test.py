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
"""Regression tests for conditional tokens in literal code examples."""

import unittest

from arxiv_latex_cleaner import tex_cleaning


class ConditionalLiteralsTest(unittest.TestCase):

  def test_literal_environment_keeps_conditional_tokens(self):
    for environment in ('verbatim', 'verbatim*', 'Verbatim', 'lstlisting',
                        'minted'):
      with self.subTest(environment=environment):
        source = (
            '\\begin{' + environment + '}\n'
            '\\iffalse example \\else alternative \\fi\n'
            '\\end{' + environment + '}\n'
        )
        self.assertEqual(
            tex_cleaning._simplify_conditional_blocks(source), source
        )

  def test_inline_verbatim_keeps_conditional_tokens(self):
    source = r'Example \verb|\iftrue A\else B\fi|.' + '\n'
    self.assertEqual(tex_cleaning._simplify_conditional_blocks(source), source)

  def test_unmatched_literal_if_does_not_disable_real_simplification(self):
    source = (
        '\\begin{verbatim}\n\\iftrue\n\\end{verbatim}\n'
        '\\iffalse private text\\fi\n'
        'Published text.\n'
    )
    self.assertEqual(
        tex_cleaning._simplify_conditional_blocks(source),
        source.replace('\\iffalse private text\\fi\n', ''),
    )

  def test_escaped_backslash_is_not_a_conditional(self):
    source = r'\\iffalse literal text\\fi' + '\n'
    self.assertEqual(tex_cleaning._simplify_conditional_blocks(source), source)

  def test_commented_conditional_is_not_executed(self):
    source = '% \\iftrue\n\\iffalse secret\\fi\nPublished text.\n'
    self.assertEqual(
        tex_cleaning._simplify_conditional_blocks(source),
        '% \\iftrue\nPublished text.\n',
    )

  def test_custom_environment_and_real_conditionals_in_cleaner(self):
    source = (
        '\\begin{code}\n\\iffalse literal \\fi\n\\end{code}\n'
        '\\iffalse remove this\\fi\n'
    )
    self.assertEqual(
        tex_cleaning._remove_comments_and_commands_to_delete(
            source, {'verbatim_environments': ['code']}
        ),
        '\\begin{code}\n\\iffalse literal \\fi\n\\end{code}\n',
    )

  def test_tokens_in_skipped_branch_are_not_executed_as_verbatim(self):
    # TeX does not execute \verb inside a skipped branch. The \fi token
    # closes the branch, leaving the delimiter and following text visible.
    source = r'\iffalse \verb|\fi| remains.' + '\n'
    self.assertEqual(
        tex_cleaning._simplify_conditional_blocks(source), '| remains.\n'
    )

  def test_literal_example_inside_true_branch_survives(self):
    source = (
        '\\iftrue\n'
        '\\begin{verbatim}\n\\iffalse example\\fi\n\\end{verbatim}\n'
        '\\else\nhidden\n\\fi\n'
    )
    self.assertEqual(
        tex_cleaning._simplify_conditional_blocks(source),
        '\\begin{verbatim}\n\\iffalse example\\fi\n\\end{verbatim}\n',
    )


if __name__ == '__main__':
  unittest.main()
