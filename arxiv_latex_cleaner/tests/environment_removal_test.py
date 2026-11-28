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
"""Regression tests for exact, balanced environment removal."""

import unittest

from arxiv_latex_cleaner import tex_cleaning


class EnvironmentRemovalTest(unittest.TestCase):

  def test_nested_environment_removed_completely(self):
    source = (
        r'Before \begin{draft}outer \begin{draft}inner'
        r'\end{draft} remaining outer\end{draft} After'
    )
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'draft'), 'Before  After'
    )

  def test_starred_name_is_literal(self):
    source = (
        r'\begin{equation}keep\end{equation}'
        r'\begin{equation*}drop\end{equation*}'
    )
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'equation*'),
        r'\begin{equation}keep\end{equation}',
    )

  def test_unstarred_name_does_not_remove_starred_environment(self):
    source = r'\begin{equation*}keep\end{equation*}'
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'equation'), source
    )

  def test_unclosed_outer_environment_is_not_partially_removed(self):
    source = r'\begin{draft}outer \begin{draft}inner\end{draft}'
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'draft'), source
    )

  def test_inline_verbatim_and_code_examples_are_not_removed(self):
    source = (
        '\\begin{verbatim}\n\\begin{draft}literal\\end{draft}\n'
        '\\end{verbatim}\n'
        '\\verb|\\begin{draft}literal\\end{draft}|\n'
        '\\begin{draft}remove\\end{draft}\n'
    )
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'draft'),
        source.replace('\\begin{draft}remove\\end{draft}', ''),
    )

  def test_custom_verbatim_environment_is_respected(self):
    source = (
        '\\begin{code}\n\\begin{draft}literal\\end{draft}\n'
        '\\end{code}\n\\begin{draft}remove\\end{draft}\n'
    )
    self.assertEqual(
        tex_cleaning._remove_comments_and_commands_to_delete(
            source, {
                'verbatim_environments': ['code'],
                'environments_to_delete': ['draft'],
            }
        ),
        source.replace('\\begin{draft}remove\\end{draft}', ''),
    )

  def test_explicit_verbatim_removal_uses_first_closing_marker(self):
    source = (
        'Before\\begin{verbatim}\n\\begin{verbatim}\n'
        '\\end{verbatim}\nAfter'
    )
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'verbatim'), 'Before\nAfter'
    )

  def test_comment_environment_keeps_non_nesting_semantics(self):
    source = (
        r'Before\begin{comment}ignored \begin{comment}literal'
        r'\end{comment}After'
    )
    self.assertEqual(
        tex_cleaning._remove_environment(source, 'comment'), 'BeforeAfter'
    )


if __name__ == '__main__':
  unittest.main()
