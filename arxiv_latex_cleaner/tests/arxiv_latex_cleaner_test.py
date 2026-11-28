# coding=utf-8
# Copyright 2018 The Google Research Authors.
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

import os
from os import path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from absl.testing import parameterized
from arxiv_latex_cleaner import arxiv_latex_cleaner
from PIL import Image


def make_args(
    input_folder='foo/bar',
    resize_images=False,
    im_size=500,
    compress_pdf=False,
    pdf_im_resolution=500,
    images_allowlist=None,
    commands_to_delete=None,
    use_external_tikz='foo/bar/tikz',
):
  if images_allowlist is None:
    images_allowlist = {}
  if commands_to_delete is None:
    commands_to_delete = []
  args = {
      'input_folder': input_folder,
      'resize_images': resize_images,
      'im_size': im_size,
      'compress_pdf': compress_pdf,
      'pdf_im_resolution': pdf_im_resolution,
      'images_allowlist': images_allowlist,
      'commands_to_delete': commands_to_delete,
      'use_external_tikz': use_external_tikz,
  }
  return args


def make_contents():
  return (
      r'& \figcompfigures{'
      '\n\timage1.jpg'
      '\n}{'
      '\n\t'
      r'\ww'
      '\n}{'
      '\n\t1.0'
      '\n\t}'
      '\n& '
      r'\figcompfigures{image2.jpg}{\ww}{1.0}'
  )


def make_patterns():
  pattern = r'(?:\\figcompfigures{\s*)(?P<first>.*?)\s*}\s*{\s*(?P<second>.*?)\s*}\s*{\s*(?P<third>.*?)\s*}'
  insertion = r"""\parbox[c]{{
            {second}\linewidth
        }}{{
            \includegraphics[
                width={third}\linewidth
            ]{{
                figures/{first}
            }}
        }} """
  description = 'Replace figcompfigures'
  output = {
      'pattern': pattern,
      'insertion': insertion,
      'description': description,
  }
  return [output]


def make_search_reference_tests():
  return (
      {
          'testcase_name': 'prefix1',
          'filenames': ['include_image_yes.png', 'include_image.png'],
          'contents': '\\include{include_image_yes.png}',
          'strict': False,
          'true_outputs': ['include_image_yes.png'],
      },
      {
          'testcase_name': 'prefix2',
          'filenames': ['include_image_yes.png', 'include_image.png'],
          'contents': '\\include{include_image.png}',
          'strict': False,
          'true_outputs': ['include_image.png'],
      },
      {
          'testcase_name': 'nested_more_specific',
          'filenames': [
              'images/im_included.png',
              'images/include/images/im_included.png',
          ],
          'contents': '\\include{images/include/images/im_included.png}',
          'strict': False,
          'true_outputs': ['images/include/images/im_included.png'],
      },
      {
          'testcase_name': 'nested_less_specific',
          'filenames': [
              'images/im_included.png',
              'images/include/images/im_included.png',
          ],
          'contents': '\\include{images/im_included.png}',
          'strict': False,
          'true_outputs': [
              'images/im_included.png',
              'images/include/images/im_included.png',
          ],
      },
      {
          'testcase_name': 'nested_substring',
          'filenames': ['images/im_included.png', 'im_included.png'],
          'contents': '\\include{images/im_included.png}',
          'strict': False,
          'true_outputs': ['images/im_included.png'],
      },
      {
          'testcase_name': 'nested_diffpath',
          'filenames': ['images/im_included.png', 'figures/im_included.png'],
          'contents': '\\include{images/im_included.png}',
          'strict': False,
          'true_outputs': ['images/im_included.png'],
      },
      {
          'testcase_name': 'diffext',
          'filenames': ['tables/demo.tex', 'tables/demo.tikz', 'demo.tex'],
          'contents': '\\include{tables/demo.tex}',
          'strict': False,
          'true_outputs': ['tables/demo.tex'],
      },
      {
          'testcase_name': 'diffext2',
          'filenames': ['tables/demo.tex', 'tables/demo.tikz', 'demo.tex'],
          'contents': '\\include{tables/demo}',
          'strict': False,
          'true_outputs': ['tables/demo.tex', 'tables/demo.tikz'],
      },
      {
          'testcase_name': 'strict_prefix1',
          'filenames': ['demo_yes.tex', 'demo.tex'],
          'contents': '\\include{demo_yes.tex}',
          'strict': True,
          'true_outputs': ['demo_yes.tex'],
      },
      {
          'testcase_name': 'strict_prefix2',
          'filenames': ['demo_yes.tex', 'demo.tex'],
          'contents': '\\include{demo.tex}',
          'strict': True,
          'true_outputs': ['demo.tex'],
      },
      {
          'testcase_name': 'strict_nested_more_specific',
          'filenames': [
              'tables/table_included.csv',
              'tables/include/tables/table_included.csv',
          ],
          'contents': '\\include{tables/include/tables/table_included.csv}',
          'strict': True,
          'true_outputs': ['tables/include/tables/table_included.csv'],
      },
      {
          'testcase_name': 'strict_nested_less_specific',
          'filenames': [
              'tables/table_included.csv',
              'tables/include/tables/table_included.csv',
          ],
          'contents': '\\include{tables/table_included.csv}',
          'strict': True,
          'true_outputs': ['tables/table_included.csv'],
      },
      {
          'testcase_name': 'strict_nested_substring1',
          'filenames': ['tables/table_included.csv', 'table_included.csv'],
          'contents': '\\include{tables/table_included.csv}',
          'strict': True,
          'true_outputs': ['tables/table_included.csv'],
      },
      {
          'testcase_name': 'strict_nested_substring2',
          'filenames': ['tables/table_included.csv', 'table_included.csv'],
          'contents': '\\include{table_included.csv}',
          'strict': True,
          'true_outputs': ['table_included.csv'],
      },
      {
          'testcase_name': 'strict_nested_diffpath',
          'filenames': ['tables/table_included.csv', 'data/table_included.csv'],
          'contents': '\\include{tables/table_included.csv}',
          'strict': True,
          'true_outputs': ['tables/table_included.csv'],
      },
      {
          'testcase_name': 'strict_diffext',
          'filenames': ['tables/demo.csv', 'tables/demo.txt', 'demo.csv'],
          'contents': '\\include{tables/demo.csv}',
          'strict': True,
          'true_outputs': ['tables/demo.csv'],
      },
      {
          'testcase_name': 'path_starting_with_dot',
          'filenames': [
              './images/im_included.png',
              './figures/im_included.png',
          ],
          'contents': '\\include{./images/im_included.png}',
          'strict': False,
          'true_outputs': ['./images/im_included.png'],
      },
  )


class UnitTests(parameterized.TestCase):

  @parameterized.named_parameters(
      {
          'testcase_name': 'empty config',
          'args': make_args(),
          'config_params': {},
          'final_args': make_args(),
      },
      {
          'testcase_name': 'empty args',
          'args': {},
          'config_params': make_args(),
          'final_args': make_args(),
      },
      {
          'testcase_name': 'args and config provided',
          'args': make_args(
              images_allowlist={'path1/': 1000}, commands_to_delete=[r'\todo1']
          ),
          'config_params': make_args(
              'foo_/bar_',
              True,
              1000,
              True,
              1000,
              images_allowlist={'path2/': 1000},
              commands_to_delete=[r'\todo2'],
              use_external_tikz='foo_/bar_/tikz_',
          ),
          'final_args': make_args(
              images_allowlist={'path1/': 1000, 'path2/': 1000},
              commands_to_delete=[r'\todo1', r'\todo2'],
          ),
      },
  )
  def test_merge_args_into_config(self, args, config_params, final_args):
    self.assertEqual(
        arxiv_latex_cleaner.merge_args_into_config(args, config_params),
        final_args,
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_comment',
          'line_in': 'Foo\n',
          'true_output': 'Foo\n',
      },
      {
          'testcase_name': 'auto_ignore',
          'line_in': '%auto-ignore\n',
          'true_output': '%auto-ignore\n',
      },
      {
          'testcase_name': 'auto_ignore_middle',
          'line_in': 'Foo % auto-ignore Comment\n',
          'true_output': 'Foo % auto-ignore\n',
      },
      {
          'testcase_name': 'auto_ignore_text_with_comment',
          'line_in': 'Foo auto-ignore % Comment\n',
          'true_output': 'Foo auto-ignore %\n',
      },
      {
          'testcase_name': 'percent',
          'line_in': r'100\% accurate' + '\n',
          'true_output': r'100\% accurate' + '\n',
      },
      {
          'testcase_name': 'breakline_with_comment',
          'line_in': r'\\% comment' + '\n',
          'true_output': r'\\%' + '\n',
      },
      {
          'testcase_name': 'breakline_with_literal_percent',
          'line_in': r'\\\% no comment' + '\n',
          'true_output': r'\\\% no comment' + '\n',
      },
      {
          'testcase_name': 'breakline_with_literal_percent_and_comment',
          'line_in': r'\\\% no comment\\% comment' + '\n',
          'true_output': r'\\\% no comment\\%' + '\n',
      },
      {
          'testcase_name': 'comment',
          'line_in': '  % Comment\n',
          'true_output': '',
      },
      {
          'testcase_name': 'comment_inline',
          'line_in': 'Foo %Comment\n',
          'true_output': 'Foo %\n',
      },
      {
          'testcase_name': 'comment_inline_with_tab_and_space',
          'line_in': '\t %Y\n',
          'true_output': '',
      },
      {
          'testcase_name': 'url_with_percent',
          'line_in': '\\url{https://www.example.com/hello%20world}\n',
          'true_output': '\\url{https://www.example.com/hello%20world}\n',
      },
      {
          'testcase_name': 'comment_with_url',
          'line_in': 'Foo %\\url{https://www.example.com/hello%20world}\n',
          'true_output': 'Foo %\n',
      },
  )
  def test_remove_comments_inline(self, line_in, true_output):
    self.assertEqual(
        arxiv_latex_cleaner._remove_comments_inline(line_in), true_output
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'listing',
          'text_in': (
              'Foo % Comment\n'
              '\\begin{lstlisting}[language=C]\n'
              'x = 1 % not a comment\n'
              '  % neither is this\n'
              '\\end{lstlisting}\n'
              'Bar % Comment\n'
          ),
          'true_output': (
              'Foo %\n'
              '\\begin{lstlisting}[language=C]\n'
              'x = 1 % not a comment\n'
              '  % neither is this\n'
              '\\end{lstlisting}\n'
              'Bar %\n'
          ),
      },
      {
          'testcase_name': 'starred_verbatim',
          'text_in': '\\begin{verbatim*}\n50% off\n\\end{verbatim*}\n% Comment\n',
          'true_output': '\\begin{verbatim*}\n50% off\n\\end{verbatim*}\n',
      },
      {
          'testcase_name': 'text_before_begin_on_the_same_line',
          'text_in': 'Foo \\begin{minted}{c}\nx % y\n\\end{minted} % Comment\n',
          'true_output': 'Foo \\begin{minted}{c}\nx % y\n\\end{minted} %\n',
      },
      {
          'testcase_name': 'custom_environment',
          'text_in': '\\begin{code}\nx % y\n\\end{code}\n',
          'verbatim_environments': ['code'],
          'true_output': '\\begin{code}\nx % y\n\\end{code}\n',
      },
      {
          'testcase_name': 'unknown_environment_is_cleaned',
          'text_in': '\\begin{code}\nx % y\n\\end{code}\n',
          'true_output': '\\begin{code}\nx %\n\\end{code}\n',
      },
      {
          'testcase_name': 'commented_out_begin',
          'text_in': '% \\begin{verbatim}\nsecret % c\n\\end{verbatim}\n',
          'true_output': 'secret %\n\\end{verbatim}\n',
      },
      {
          'testcase_name': 'commented_out_begin_before_a_real_one',
          'text_in': (
              '% \\begin{verbatim}\n'
              '\\begin{verbatim}\n'
              'x % y\n'
              '\\end{verbatim}\n'
              'Foo % Comment\n'
          ),
          'true_output': '\\begin{verbatim}\nx % y\n\\end{verbatim}\nFoo %\n',
      },
      {
          'testcase_name': 'escaped_percent_before_begin',
          'text_in': '100\\% \\begin{verbatim}\nx % y\n\\end{verbatim}\n',
          'true_output': '100\\% \\begin{verbatim}\nx % y\n\\end{verbatim}\n',
      },
  )
  def test_remove_comments(self, text_in, true_output, verbatim_environments=()):
    self.assertEqual(
        arxiv_latex_cleaner._remove_comments(text_in, verbatim_environments),
        true_output,
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_command',
          'text_in': 'Foo\nFoo2\n',
          'keep_text': False,
          'true_output': 'Foo\nFoo2\n',
      },
      {
          'testcase_name': 'command_not_removed',
          'text_in': '\\textit{Foo\nFoo2}\n',
          'keep_text': False,
          'true_output': '\\textit{Foo\nFoo2}\n',
      },
      {
          'testcase_name': 'command_no_end_line_removed',
          'text_in': 'A\\todo{B\nC}D\nE\n\\end{document}',
          'keep_text': False,
          'true_output': 'AD\nE\n\\end{document}',
      },
      {
          'testcase_name': 'command_with_end_line_removed',
          'text_in': 'A\n\\todo{B\nC}\nD\n\\end{document}',
          'keep_text': False,
          'true_output': 'A\n%\nD\n\\end{document}',
      },
      {
          'testcase_name': 'command_with_optional_arguments_start',
          'text_in': 'A\n\\todo[B]{C\nD}\nE\n\\end{document}',
          'keep_text': False,
          'true_output': 'A\n%\nE\n\\end{document}',
      },
      {
          'testcase_name': 'command_with_optional_arguments_end',
          'text_in': 'A\n\\todo{B\nC}[D]\nE\n\\end{document}',
          'keep_text': False,
          'true_output': 'A\n%\nE\n\\end{document}',
      },
      {
          'testcase_name': 'no_command_keep_text',
          'text_in': 'Foo\nFoo2\n',
          'keep_text': True,
          'true_output': 'Foo\nFoo2\n',
      },
      {
          'testcase_name': 'command_not_removed_keep_text',
          'text_in': '\\textit{Foo\nFoo2}\n',
          'keep_text': True,
          'true_output': '\\textit{Foo\nFoo2}\n',
      },
      {
          'testcase_name': 'command_no_end_line_removed_keep_text',
          'text_in': 'A\\todo{B\nC}D\nE\n\\end{document}',
          'keep_text': True,
          'true_output': 'AB\nCD\nE\n\\end{document}',
      },
      {
          'testcase_name': 'command_with_end_line_removed_keep_text',
          'text_in': 'A\n\\todo{B\nC}\nD\n\\end{document}',
          'keep_text': True,
          'true_output': 'A\nB\nC\nD\n\\end{document}',
      },
      {
          'testcase_name': 'nested_command_keep_text',
          'text_in': 'A\n\\todo{B\n\\todo{C}}\nD\n\\end{document}',
          'keep_text': True,
          'true_output': 'A\nB\nC\nD\n\\end{document}',
      },
      {
          'testcase_name': 'command_with_optional_arguments_start_keep_text',
          'text_in': 'A\n\\todo[B]{C\nD}\nE\n\\end{document}',
          'keep_text': True,
          'true_output': 'A\nC\nD\nE\n\\end{document}',
      },
      {
          'testcase_name': 'command_with_optional_arguments_end_keep_text',
          'text_in': 'A\n\\todo{B\nC}[D]\nE\n\\end{document}',
          'keep_text': True,
          'true_output': 'A\nB\nC\nE\n\\end{document}',
      },
      {
          'testcase_name': 'deeply_nested_command_keep_text',
          'text_in': 'A\n\\todo{B\n\\emph{C\\footnote{\\textbf{D}}}}\nE\n\\end{document}',
          'keep_text': True,
          'true_output': (
              'A\nB\n\\emph{C\\footnote{\\textbf{D}}}\nE\n\\end{document}'
          ),
      },
  )
  def test_remove_command(self, text_in, keep_text, true_output):
    self.assertEqual(
        arxiv_latex_cleaner._remove_command(text_in, 'todo', keep_text),
        true_output,
    )

  @parameterized.named_parameters(
      {
          # '.' would match any character if not escaped, so the similarly
          # named '\todoX' command would be wrongly removed as well.
          'testcase_name': 'dot',
          'command': 'todo.',
          'kept_command': '\\todoX{B}',
          'removed_command': '\\todo.{C}',
      },
      {
          # '*' is a quantifier; unescaped, the pattern would not match the
          # literal command '\star*' at all.
          'testcase_name': 'star',
          'command': 'star*',
          'kept_command': '\\start{B}',
          'removed_command': '\\star*{C}',
      },
      {
          # '+' is a quantifier; unescaped it changes which text matches.
          'testcase_name': 'plus',
          'command': 'foo+',
          'kept_command': '\\foobar{B}',
          'removed_command': '\\foo+{C}',
      },
  )
  def test_remove_command_escapes_regex_metacharacters_in_name(
      self, command, kept_command, removed_command
  ):
    # A command name with regex metacharacters must be matched literally. The
    # similarly named command without the metacharacter must be left untouched,
    # and the targeted command must be removed.
    text = 'A ' + kept_command + ' B ' + removed_command + ' C\n'
    output = arxiv_latex_cleaner._remove_command(text, command, False)
    self.assertIn(kept_command, output)
    self.assertNotIn(removed_command, output)

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_environment',
          'text_in': 'Foo\n',
          'true_output': 'Foo\n',
      },
      {
          'testcase_name': 'environment_not_removed',
          'text_in': 'Foo\n\\begin{equation}\n3x+2\n\\end{equation}\nFoo',
          'true_output': 'Foo\n\\begin{equation}\n3x+2\n\\end{equation}\nFoo',
      },
      {
          'testcase_name': 'environment_removed',
          'text_in': 'Foo\\begin{comment}\n3x+2\n\\end{comment}\nFoo',
          'true_output': 'Foo\nFoo',
      },
  )
  def test_remove_environment(self, text_in, true_output):
    self.assertEqual(
        arxiv_latex_cleaner._remove_environment(text_in, 'comment'), true_output
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_iffalse',
          'text_in': 'Foo\n',
          'true_output': 'Foo\n',
      },
      {
          'testcase_name': 'if_not_removed',
          'text_in': '\\ifvar\n\\ifvar\nFoo\n\\fi\n\\fi\n',
          'true_output': '\\ifvar\n\\ifvar\nFoo\n\\fi\n\\fi\n',
      },
      {
          'testcase_name': 'if_removed_with_nested_ifvar',
          'text_in': '\\ifvar\n\\iffalse\n\\ifvar\nFoo\n\\fi\n\\fi\n\\fi\n',
          'true_output': '\\ifvar\n\\fi\n',
      },
      {
          'testcase_name': 'if_removed_with_nested_iffalse',
          'text_in': '\\ifvar\n\\iffalse\n\\iffalse\nFoo\n\\fi\n\\fi\n\\fi\n',
          'true_output': '\\ifvar\n\\fi\n',
      },
      {
          'testcase_name': 'if_removed_with_nested_iftrue',
          'text_in': '\\iftrue\n\\iftrue Foo\n\\fi\n\\fi\n',
          'true_output': 'Foo\n',
      },
      {
          'testcase_name': 'if_removed_eof',
          'text_in': '\\iffalse\nFoo\n\\fi',
          'true_output': '',
      },
      {
          'testcase_name': 'if_removed_space',
          'text_in': '\\iffalse\nFoo\n\\fi ',
          'true_output': '',
      },
      {
          'testcase_name': 'if_removed_backslash',
          'text_in': '\\iffalse\nFoo\n\\fi\\end{document}',
          'true_output': '\\end{document}',
      },
      {
          'testcase_name': 'commands_not_removed',
          'text_in': '\\newcommand\\figref[1]{Figure~\\ref{fig:\\#1}}',
          'true_output': '\\newcommand\\figref[1]{Figure~\\ref{fig:\\#1}}',
      },
      {
          'testcase_name': 'iffalse_else_sustained',
          'text_in': '\\iffalse not there\\else here\\fi',
          'true_output': 'here',
      },
      {
          'testcase_name': 'iftrue_else_removed',
          'text_in': '\\iftrue expected\\else not expected\\fi',
          'true_output': 'expected',
      },
      # A common(?) misconception is that `\if0 ... \fi` would remove and 
      # `\if1 ... fi` would retain the enclosed text.
      # However, `\if<token1><token2> ... \fi` compares <token1> and <token2>,
      # and based on that, removes or retains the enclosed text
      # (see Knuth's texbook, Chapter 20, page 208).
      {
          'testcase_name': 'if0_removed',
          'text_in': r'\if0 to be removed\fi',
          'true_output': '',
      },
      {
          'testcase_name': 'if0_retained',
          'text_in': r'\if00 not to be removed\fi',
          'true_output': ' not to be removed',
      },
      {
          'testcase_name': 'if00 retains blank line',
          'text_in': 'test\\if00\n\ntest2\\fi',
          'true_output': 'test\n\ntest2',
      },
      {
          'testcase_name': 'if1_removed',
          'text_in': r'\if 1 to be removed\fi',
          'true_output': '',
      },
      {
          'testcase_name': 'if1_retained',
          'text_in': r'\if 11 not to be removed\fi',
          'true_output': ' not to be removed',
      },
      {
          'testcase_name': 'new_if_ignored',
          'text_in': '\\newif  \\ifvar \\ifvar\\iffalse test\\fi\\fi',
          'true_output': '\\newif  \\ifvar \\ifvar\\fi',
      },
      {
          'testcase_name': 'known exceptions (iff) ignored in \\iffalse',
          'text_in': '\\iffalse \\iff\\fi',
          'true_output': '',
      },
      {
          'testcase_name': 'known exceptions (iff) ignored in \\iftrue',
          'text_in': '\\iftrue\\iff\\else\\fi',
          'true_output': '\\iff',
      },
      {
            'testcase_name': 'inline conditional block with and without command',
            'text_in': 'Inline block\\quad\\iftrue with \\fi and \\iftrue without \\fi command in front.',
            'true_output': 'Inline block\\quad with and without command in front.'
      },
      {
            'testcase_name': 'does not create new blank lines',
            'text_in': '\\iffalse hidden \\fi\n',
            'true_output': ''
      },
      {
            'testcase_name': 'does not remove existing blank lines',
            'text_in': '\\iffalse hidden \\fi\n\n',
            'true_output': '\n'
      },
      {
            'testcase_name': 'numbers after \\fi are retained.',
            'text_in': r'\iffalse x\fi1' + '\n',
            'true_output': '1\n'
      },
      {
            'testcase_name': 'text after conditional is retained even if no newline occurs',
            'text_in': r'\iffalse x\fi1',
            'true_output': '1'
      }
  )
  def test_simplify_conditional_blocks(self, text_in, true_output):
    self.assertEqual(
        arxiv_latex_cleaner._simplify_conditional_blocks(text_in), true_output
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'all_pass',
          'inputs': ['abc', 'bca'],
          'patterns': ['a'],
          'true_outputs': ['abc', 'bca'],
      },
      {
          'testcase_name': 'not_all_pass',
          'inputs': ['abc', 'bca'],
          'patterns': ['a$'],
          'true_outputs': ['bca'],
      },
  )
  def test_keep_pattern(self, inputs, patterns, true_outputs):
    self.assertEqual(
        list(arxiv_latex_cleaner._keep_pattern(inputs, patterns)), true_outputs
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'all_pass',
          'inputs': ['abc', 'bca'],
          'patterns': ['a'],
          'true_outputs': [],
      },
      {
          'testcase_name': 'not_all_pass',
          'inputs': ['abc', 'bca'],
          'patterns': ['a$'],
          'true_outputs': ['abc'],
      },
  )
  def test_remove_pattern(self, inputs, patterns, true_outputs):
    self.assertEqual(
        list(arxiv_latex_cleaner._remove_pattern(inputs, patterns)),
        true_outputs,
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'replace_contents',
          'content': make_contents(),
          'patterns_and_insertions': make_patterns(),
          'true_outputs': (
              r'& \parbox[c]{\ww\linewidth}{\includegraphics[width=1.0\linewidth]{figures/image1.jpg}}'
              '\n'
              r'& \parbox[c]{\ww\linewidth}{\includegraphics[width=1.0\linewidth]{figures/image2.jpg}}'
          ),
      },
  )
  def test_find_and_replace_patterns(
      self, content, patterns_and_insertions, true_outputs
  ):
    output = arxiv_latex_cleaner._find_and_replace_patterns(
        content, patterns_and_insertions
    )
    output = arxiv_latex_cleaner.strip_whitespace(output)
    true_outputs = arxiv_latex_cleaner.strip_whitespace(true_outputs)
    self.assertEqual(output, true_outputs)

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_tikz',
          'text_in': 'Foo\n',
          'figures_in': ['ext_tikz/test1.pdf', 'ext_tikz/test2.pdf'],
          'true_output': 'Foo\n',
      },
      {
          'testcase_name': 'tikz_no_match',
          'text_in': (
              'Foo\\tikzsetnextfilename{test_no_match}\n\\begin{tikzpicture}\n\\node'
              ' (test) at (0,0) {Test1};\n\\end{tikzpicture}\nFoo'
          ),
          'figures_in': ['ext_tikz/test1.pdf', 'ext_tikz/test2.pdf'],
          'true_output': (
              'Foo\\tikzsetnextfilename{test_no_match}\n\\begin{tikzpicture}\n\\node'
              ' (test) at (0,0) {Test1};\n\\end{tikzpicture}\nFoo'
          ),
      },
      {
          'testcase_name': 'tikz_match',
          'text_in': (
              'Foo\\tikzsetnextfilename{test2}\n\\begin{tikzpicture}\n\\node'
              ' (test) at (0,0) {Test1};\n\\end{tikzpicture}\nFoo'
          ),
          'figures_in': ['ext_tikz/test1.pdf', 'ext_tikz/test2.pdf'],
          'true_output': 'Foo\\includegraphics{ext_tikz/test2.pdf}\nFoo',
      },
  )
  def test_replace_tikzpictures(self, text_in, figures_in, true_output):
    self.assertEqual(
        arxiv_latex_cleaner._replace_tikzpictures(text_in, figures_in),
        true_output,
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_includesvg',
          'text_in': 'Foo\n',
          'figures_in': [
              'ext_svg/test1-tex.pdf_tex',
              'ext_svg/test2-tex.pdf_tex',
          ],
          'true_output': 'Foo\n',
      },
      {
          'testcase_name': 'includesvg_no_match',
          'text_in': 'Foo\\includesvg{test_no_match}\nFoo',
          'figures_in': [
              'ext_svg/test1-tex.pdf_tex',
              'ext_svg/test2-tex.pdf_tex',
          ],
          'true_output': 'Foo\\includesvg{test_no_match}\nFoo',
      },
      {
          'testcase_name': 'includesvg_match',
          'text_in': 'Foo\\includesvg{test2}\nFoo',
          'figures_in': [
              'ext_svg/test1-tex.pdf_tex',
              'ext_svg/test2-tex.pdf_tex',
          ],
          'true_output': 'Foo\\includeinkscape{ext_svg/test2-tex.pdf_tex}\nFoo',
      },
      {
          'testcase_name': 'includesvg_match_with_options',
          'text_in': 'Foo\\includesvg[width=\\linewidth,scale=0.40]{figs/persdf/test2}\nFoo',
          'figures_in': [
              'ext_svg/test1-tex.pdf_tex',
              'ext_svg/test2-tex.pdf_tex',
          ],
          'true_output': 'Foo\\includeinkscape[width=\\linewidth,scale=0.40]{ext_svg/test2-tex.pdf_tex}\nFoo',
      },
      {
          'testcase_name': 'includesvg_match_with_options_with_suffix',
          'text_in': 'Foo\\includesvg[width=\\linewidth]{figs/test2.svg}\nFoo',
          'figures_in': [
              'ext_svg/test1-tex.pdf_tex',
              'ext_svg/test2_svg-tex.pdf_tex',
          ],
          'true_output': 'Foo\\includeinkscape[width=\\linewidth]{ext_svg/test2_svg-tex.pdf_tex}\nFoo',
      },
      {
          'testcase_name': 'includesvg_match_with_options_with_dot_with_suffix',
          'text_in': (
              'Foo\\includesvg[width=\\linewidth]{figs/test2-0.9.svg}\nFoo'
          ),
          'figures_in': [
              'ext_svg/test1-tex.pdf_tex',
              'ext_svg/test2-0.9_svg-tex.pdf_tex',
          ],
          'true_output': 'Foo\\includeinkscape[width=\\linewidth]{ext_svg/test2-0.9_svg-tex.pdf_tex}\nFoo',
      },
  )
  def test_replace_includesvg(self, text_in, figures_in, true_output):
    self.assertEqual(
        arxiv_latex_cleaner._replace_includesvg(text_in, figures_in),
        true_output,
    )

  @parameterized.named_parameters(
      {
          'testcase_name': 'no_input',
          'tex_contents': {'main.tex': 'Foo\nFoo2\n'},
          'true_output': 'Foo\nFoo2\n',
          'true_merged_files': set(),
      },
      {
          'testcase_name': 'input_with_extension',
          'tex_contents': {
              'main.tex': 'A\n\\input{section.tex}\nB\n',
              'section.tex': 'C\nD\n',
          },
          'true_output': 'A\nC\nD\n\nB\n',
          'true_merged_files': {'section.tex'},
      },
      {
          'testcase_name': 'input_without_extension',
          'tex_contents': {
              'main.tex': 'A\n\\input{section}\nB\n',
              'section.tex': 'C\nD\n',
          },
          'true_output': 'A\nC\nD\n\nB\n',
          'true_merged_files': {'section.tex'},
      },
      {
          'testcase_name': 'input_tikz',
          'tex_contents': {
              'main.tex': 'A\n\\input{figures/figure.tikz}\nB\n',
              'figures/figure.tikz': 'C\n',
          },
          'true_output': 'A\nC\n\nB\n',
          'true_merged_files': {'figures/figure.tikz'},
      },
      {
          'testcase_name': 'input_path_starting_with_dot',
          'tex_contents': {
              'main.tex': 'A\n\\input{./figures/section.tex}\nB\n',
              'figures/section.tex': 'C\n',
          },
          'true_output': 'A\nC\n\nB\n',
          'true_merged_files': {'figures/section.tex'},
      },
      {
          'testcase_name': 'input_recursive',
          'tex_contents': {
              'main.tex': 'A\n\\input{section.tex}\nB\n',
              'section.tex': 'C\n\\input{subsection.tex}\nD\n',
              'subsection.tex': 'E\n',
          },
          'true_output': 'A\nC\nE\n\nD\n\nB\n',
          'true_merged_files': {'section.tex', 'subsection.tex'},
      },
      {
          'testcase_name': 'input_twice',
          'tex_contents': {
              'main.tex': '\\input{table.tex}\n\\input{table.tex}\n',
              'table.tex': 'C\n',
          },
          'true_output': 'C\n\nC\n\n',
          'true_merged_files': {'table.tex'},
      },
      {
          'testcase_name': 'input_with_comments',
          'tex_contents': {
              'main.tex': 'A\n\\input{%\n  section.tex%\n}\nB\n',
              'section.tex': 'C\n',
          },
          'true_output': 'A\nC\n\nB\n',
          'true_merged_files': {'section.tex'},
      },
      {
          'testcase_name': 'input_with_bom',
          'tex_contents': {
              'main.tex': 'A\n\\input{section.tex}\nB\n',
              'section.tex': '\ufeffC\n',
          },
          'true_output': 'A\nC\n\nB\n',
          'true_merged_files': {'section.tex'},
      },
      {
          'testcase_name': 'include',
          'tex_contents': {
              'main.tex': 'A\n\\include{chapter}\nB\n',
              'chapter.tex': 'C\n',
          },
          'true_output': 'A\n\\clearpage{}\nC\n\\clearpage{}\n\nB\n',
          'true_merged_files': {'chapter.tex'},
      },
      {
          'testcase_name': 'include_recursive_input',
          'tex_contents': {
              'main.tex': 'A\n\\include{chapter}\nB\n',
              'chapter.tex': 'C\n\\input{section.tex}\nD\n',
              'section.tex': 'E\n',
          },
          'true_output': 'A\n\\clearpage{}\nC\nE\n\nD\n\\clearpage{}\n\nB\n',
          'true_merged_files': {'chapter.tex', 'section.tex'},
      },
      {
          'testcase_name': 'input_not_found_untouched',
          'tex_contents': {'main.tex': 'A\n\\input{missing.tex}\nB\n'},
          'true_output': 'A\n\\input{missing.tex}\nB\n',
          'true_merged_files': set(),
      },
      {
          'testcase_name': 'include_not_found_untouched',
          'tex_contents': {'main.tex': 'A\n\\include{missing}\nB\n'},
          'true_output': 'A\n\\include{missing}\nB\n',
          'true_merged_files': set(),
      },
      {
          'testcase_name': 'input_circular_untouched',
          'tex_contents': {'main.tex': 'A\n\\input{main.tex}\nB\n'},
          'true_output': 'A\n\\input{main.tex}\nB\n',
          'true_merged_files': set(),
      },
      {
          'testcase_name': 'includegraphics_untouched',
          'tex_contents': {
              'main.tex': 'A\n\\includegraphics{figures/figure.tikz}\nB\n',
              'figures/figure.tikz': 'C\n',
          },
          'true_output': 'A\n\\includegraphics{figures/figure.tikz}\nB\n',
          'true_merged_files': set(),
      },
  )
  def test_merge_tex_files(self, tex_contents, true_output, true_merged_files):
    merged_files = set()
    self.assertEqual(
        arxiv_latex_cleaner._merge_tex_files(
            'main.tex', tex_contents, merged_files
        ),
        true_output,
    )
    self.assertSetEqual(merged_files, true_merged_files)

  @parameterized.named_parameters(*make_search_reference_tests())
  def test_search_reference_weak(
      self, filenames, contents, strict, true_outputs
  ):
    cleaner_outputs = []
    for filename in filenames:
      reference = arxiv_latex_cleaner._search_reference(
          filename, contents, strict
      )
      if reference is not None:
        cleaner_outputs.append(filename)

    # weak check (passes as long as cleaner includes a superset of the true_output)
    for true_output in true_outputs:
      self.assertIn(true_output, cleaner_outputs)

  @parameterized.named_parameters(*make_search_reference_tests())
  def test_search_reference_strong(
      self, filenames, contents, strict, true_outputs
  ):
    cleaner_outputs = []
    for filename in filenames:
      reference = arxiv_latex_cleaner._search_reference(
          filename, contents, strict
      )
      if reference is not None:
        cleaner_outputs.append(filename)

    # strong check (set of files must match exactly)
    weak_check_result = set(true_outputs).issubset(cleaner_outputs)
    if weak_check_result:
      msg = 'not fatal, cleaner included more files than necessary'
    else:
      msg = 'fatal, see test_search_reference_weak'
    self.assertEqual(cleaner_outputs, true_outputs, msg)

  @parameterized.named_parameters(
      {
          'testcase_name': 'three_parent',
          'filename': 'long/path/to/img.ext',
          'content_strs': [
              # match
              '{img.ext}',
              '{to/img.ext}',
              '{path/to/img.ext}',
              '{long/path/to/img.ext}',
              '{%\nimg.ext  }',
              '{to/img.ext % \n}',
              '{  \npath/to/img.ext\n}',
              '{ \n \nlong/path/to/img.ext\n}',
              '{img}',
              '{to/img}',
              '{path/to/img}',
              '{long/path/to/img}',
              # dont match
              '{from/img.ext}',
              '{from/img}',
              '{imgoext}',
              '{from/imgo}',
              '{ \n long/\npath/to/img.ext\n}',
              '{path/img.ext}',
              '{long/img.ext}',
              '{long/path/img.ext}',
              '{long/to/img.ext}',
              '{path/img}',
              '{long/img}',
              '{long/path/img}',
              '{long/to/img}',
          ],
          'strict': False,
          'true_outputs': [True] * 12 + [False] * 13,
      },
      {
          'testcase_name': 'two_parent',
          'filename': 'path/to/img.ext',
          'content_strs': [
              # match
              '{img.ext}',
              '{to/img.ext}',
              '{path/to/img.ext}',
              '{%\nimg.ext  }',
              '{to/img.ext % \n}',
              '{  \npath/to/img.ext\n}',
              '{img}',
              '{to/img}',
              '{path/to/img}',
              # dont match
              '{long/path/to/img.ext}',
              '{ \n \nlong/path/to/img.ext\n}',
              '{long/path/to/img}',
              '{from/img.ext}',
              '{from/img}',
              '{imgoext}',
              '{from/imgo}',
              '{ \n long/\npath/to/img.ext\n}',
              '{path/img.ext}',
              '{long/img.ext}',
              '{long/path/img.ext}',
              '{long/to/img.ext}',
              '{path/img}',
              '{long/img}',
              '{long/path/img}',
              '{long/to/img}',
          ],
          'strict': False,
          'true_outputs': [True] * 9 + [False] * 16,
      },
      {
          'testcase_name': 'one_parent',
          'filename': 'to/img.ext',
          'content_strs': [
              # match
              '{img.ext}',
              '{to/img.ext}',
              '{%\nimg.ext  }',
              '{to/img.ext % \n}',
              '{img}',
              '{to/img}',
              # dont match
              '{long/path/to/img}',
              '{path/to/img}',
              '{ \n \nlong/path/to/img.ext\n}',
              '{  \npath/to/img.ext\n}',
              '{long/path/to/img.ext}',
              '{path/to/img.ext}',
              '{from/img.ext}',
              '{from/img}',
              '{imgoext}',
              '{from/imgo}',
              '{ \n long/\npath/to/img.ext\n}',
              '{path/img.ext}',
              '{long/img.ext}',
              '{long/path/img.ext}',
              '{long/to/img.ext}',
              '{path/img}',
              '{long/img}',
              '{long/path/img}',
              '{long/to/img}',
          ],
          'strict': False,
          'true_outputs': [True] * 6 + [False] * 19,
      },
      {
          'testcase_name': 'two_parent_strict',
          'filename': 'path/to/img.ext',
          'content_strs': [
              # match
              '{path/to/img.ext}',
              '{  \npath/to/img.ext\n}',
              # dont match
              '{img.ext}',
              '{to/img.ext}',
              '{%\nimg.ext  }',
              '{to/img.ext % \n}',
              '{img}',
              '{to/img}',
              '{path/to/img}',
              '{long/path/to/img.ext}',
              '{ \n \nlong/path/to/img.ext\n}',
              '{long/path/to/img}',
              '{from/img.ext}',
              '{from/img}',
              '{imgoext}',
              '{from/imgo}',
              '{ \n long/\npath/to/img.ext\n}',
              '{path/img.ext}',
              '{long/img.ext}',
              '{long/path/img.ext}',
              '{long/to/img.ext}',
              '{path/img}',
              '{long/img}',
              '{long/path/img}',
              '{long/to/img}',
          ],
          'strict': True,
          'true_outputs': [True] * 2 + [False] * 23,
      },
  )
  def test_search_reference_filewise(
      self, filename, content_strs, strict, true_outputs
  ):
    if len(content_strs) != len(true_outputs):
      raise ValueError(
          "number of true_outputs doesn't match number of content strs"
      )
    for content, true_output in zip(content_strs, true_outputs):
      reference = arxiv_latex_cleaner._search_reference(
          filename, content, strict
      )
      matched = reference is not None
      msg_not = ' ' if true_output else ' not '
      msg_fmt = 'file {} should' + msg_not + 'have matched latex reference {}'
      msg = msg_fmt.format(filename, content)
      self.assertEqual(matched, true_output, msg)

  @parameterized.named_parameters(
      {
          'testcase_name': 'space_and_injected_flags',
          'origin_folder': 'origin',
          'destination_folder': 'dest',
          'filename': 'dir -dNOSAFER -sOutputFile=%pipe%id/fig 1.pdf',
          'resolution': 300,
      },
      {
          'testcase_name': 'leading_at_and_dash',
          'origin_folder': '@evil',
          'destination_folder': '-dest',
          'filename': '-dNOSAFER.pdf',
          'resolution': '150',
      },
      {
          'testcase_name': 'percent_format_specifiers',
          'origin_folder': 'origin',
          'destination_folder': 'dest',
          'filename': 'fig_%d_100%.pdf',
          'resolution': 500,
      },
  )
  def test_resize_pdf_figure_argv_no_injection(
      self, origin_folder, destination_folder, filename, resolution
  ):
    with tempfile.TemporaryDirectory() as tmp_dir:
      origin_folder = os.path.join(tmp_dir, origin_folder)
      destination_folder = os.path.join(tmp_dir, destination_folder)
      expected_input = os.path.abspath(os.path.join(origin_folder, filename))
      expected_output = os.path.abspath(
          os.path.join(destination_folder, filename)
      )
      os.makedirs(os.path.dirname(expected_input), exist_ok=True)
      os.makedirs(os.path.dirname(expected_output), exist_ok=True)
      with open(expected_input, 'wb') as original:
        original.write(b'%PDF-1.4 original')

      def fake_run(command, **kwargs):
        output_arg = next(
            arg for arg in command if arg.startswith('-sOutputFile=')
        )
        staged_output = output_arg.split('=', 1)[1].replace('%%', '%')
        self.assertEqual(
            os.path.dirname(os.path.dirname(staged_output)),
            os.path.dirname(expected_output),
        )
        self.assertEqual(
            output_arg, '-sOutputFile=' + staged_output.replace('%', '%%')
        )
        expected_command = [
            'gs',
            '-sDEVICE=pdfwrite',
            '-dCompatibilityLevel=1.4',
            '-dSAFER',
            '-dNOPAUSE',
            '-dQUIET',
            '-dBATCH',
            '-dDownsampleColorImages=true',
            f'-dColorImageResolution={int(resolution)}',
            '-dColorImageDownsampleThreshold=1.0',
            '-dAutoRotatePages=/None',
            output_arg,
            '-f',
            expected_input,
        ]
        self.assertEqual(command, expected_command)
        self.assertEqual(kwargs, {
            'check': True, 'timeout': 10,
            'stdout': subprocess.PIPE, 'stderr': subprocess.PIPE,
        })
        with open(staged_output, 'wb') as output:
          output.write(b'%PDF-1.4 compressed')
        return subprocess.CompletedProcess(command, 0)

      with mock.patch.object(subprocess, 'run', side_effect=fake_run) as run:
        arxiv_latex_cleaner._resize_pdf_figure(
            filename, origin_folder, destination_folder, resolution
        )
      run.assert_called_once()
      with open(expected_output, 'rb') as output:
        self.assertEqual(output.read(), b'%PDF-1.4 compressed')


class PdfCompressionTests(unittest.TestCase):

  @unittest.skipIf(shutil.which('gs') is None, 'Ghostscript is not installed.')
  def test_compress_pdf_prevents_argv_injection(self):
    with tempfile.TemporaryDirectory() as tmp_dir:
      canary_file = os.path.join(tmp_dir, 'canary.txt')
      canary_script = os.path.join(tmp_dir, 'trigger_canary.sh')
      with open(canary_script, 'w', encoding='utf-8') as f:
        f.write(f'#!/bin/sh\necho triggered > "{canary_file}"\n')
      os.chmod(canary_script, 0o755)

      input_dir = os.path.join(tmp_dir, 'proj')
      crafted_subdir = f'x_%d -dNOSAFER -sOutputFile=%pipe%{canary_script} y'
      pdf_dir = os.path.join(input_dir, crafted_subdir)
      os.makedirs(pdf_dir)

      pdf_filename = 'fig 1.pdf'
      shutil.copy(
          'test_data/tex/ext_tikz/test1.pdf',
          os.path.join(pdf_dir, pdf_filename),
      )
      with open(
          os.path.join(input_dir, 'main.tex'), 'w', encoding='utf-8'
      ) as f:
        f.write(
            '\\documentclass{article}\n'
            '\\begin{document}\n'
            '\\includegraphics{fig 1}\n'
            '\\end{document}\n'
        )

      arxiv_latex_cleaner.run_arxiv_cleaner({
          'input_folder': input_dir,
          'images_allowlist': {},
          'resize_images': False,
          'im_size': 500,
          'compress_pdf': True,
          'pdf_im_resolution': 150,
          'commands_to_delete': [],
          'commands_only_to_delete': [],
          'environments_to_delete': [],
          'keep_bib': False,
      })

      self.assertFalse(os.path.exists(canary_file))
      expected_pdf = os.path.join(
          f'{input_dir}_arXiv', crafted_subdir, pdf_filename
      )
      self.assertTrue(os.path.isfile(expected_pdf))
      with open(expected_pdf, 'rb') as f:
        self.assertTrue(f.read(8).startswith(b'%PDF-1.4'))


class IntegrationTests(parameterized.TestCase):

  def setUp(self):
    super(IntegrationTests, self).setUp()
    self.out_path = 'test_data/tex_arXiv'

  def _compare_files(self, filename, filename_true):
    if path.splitext(filename)[1].lower() in ['.jpg', '.jpeg', '.png']:
      with Image.open(filename) as im, Image.open(filename_true) as im_true:
        # We check only the sizes of the images, checking pixels would be too
        # complicated in case the resize implementations change.
        self.assertEqual(
            im.size,
            im_true.size,
            'Images {:s} was not resized properly.'.format(filename),
        )
    else:
      # Checks if text files are equal without taking in account end of line
      # characters.
      with open(filename, 'rb') as f:
        processed_content = f.read().splitlines()
      with open(filename_true, 'rb') as f:
        groundtruth_content = f.read().splitlines()

      self.assertEqual(
          processed_content,
          groundtruth_content,
          '{:s} and {:s} are not equal.'.format(filename, filename_true),
      )

  @parameterized.named_parameters(
      {'testcase_name': 'from_dir', 'input_dir': 'test_data/tex'},
      {'testcase_name': 'from_zip', 'input_dir': 'test_data/tex.zip'},
  )
  def test_complete(self, input_dir):
    out_path_true = 'test_data/tex_arXiv_true'

    # Make sure the folder does not exist, since we erase it in the test.
    if path.isdir(self.out_path):
      raise RuntimeError(
          'The folder {:s} should not exist.'.format(self.out_path)
      )

    arxiv_latex_cleaner.run_arxiv_cleaner({
        'input_folder': input_dir,
        'images_allowlist': {
            'images/im2_included.jpg': 200,
            'images/im3_included.png': 400,
        },
        'resize_images': True,
        'im_size': 100,
        'compress_pdf': False,
        'pdf_im_resolution': 500,
        'commands_to_delete': ['mytodo'],
        'commands_only_to_delete': ['red'],
        'if_exceptions': ['iffalt'],
        'environments_to_delete': ['mynote'],
        'use_external_tikz': 'ext_tikz',
        'keep_bib': False,
    })

    # Checks the set of files is the same as in the true folder.
    out_files = set(arxiv_latex_cleaner._list_all_files(self.out_path))
    out_files_true = set(arxiv_latex_cleaner._list_all_files(out_path_true))
    self.assertSetEqual(out_files, out_files_true)

    # Compares the contents of each file against the true value.
    for f1 in out_files:
      self._compare_files(
          path.join(self.out_path, f1), path.join(out_path_true, f1)
      )

  @parameterized.named_parameters(
      {'testcase_name': 'from_dir', 'input_dir': 'test_data/tex'},
      {'testcase_name': 'from_zip', 'input_dir': 'test_data/tex.zip'},
  )
  def test_png2jpg(self, input_dir):
    out_path_true = 'test_data/tex_arXiv_png2jpg_true'

    # Make sure the folder does not exist, since we erase it in the test.
    if path.isdir(self.out_path):
      raise RuntimeError(
          'The folder {:s} should not exist.'.format(self.out_path)
      )

    arxiv_latex_cleaner.run_arxiv_cleaner({
        'input_folder': input_dir,
        'images_allowlist': {
            # 'images/im2_included.jpg': 200,
            # 'images/im3_included.png': 400,
        },
        'resize_images': False,
        'im_size': 100,
        'compress_pdf': False,
        'pdf_im_resolution': 500,
        'commands_to_delete': ['mytodo'],
        'commands_only_to_delete': ['red'],
        'if_exceptions': ['iffalt'],
        'environments_to_delete': ['mynote'],
        'use_external_tikz': 'ext_tikz',
        'keep_bib': False,
        'convert_png_to_jpg': True,
        'png_quality': 50,
        'png_size_threshold': 0.5,
    })

    # Checks the set of files is the same as in the true folder.
    out_files = set(arxiv_latex_cleaner._list_all_files(self.out_path))
    out_files_true = set(arxiv_latex_cleaner._list_all_files(out_path_true))
    self.assertSetEqual(out_files, out_files_true)

    # Compares the contents of each file against the true value.
    for f1 in out_files:
      if path.splitext(path.join(self.out_path, f1))[1].lower() in ['.jpg', '.jpeg', '.png']:
        # check if all png files have been renamed to jpg
        self.assertTrue(path.splitext(f1)[1].lower() != '.png', f'{f1} is not renamed to jpg')

      else:
        self._compare_files(
            path.join(self.out_path, f1), path.join(out_path_true, f1)
        )

  @parameterized.named_parameters(
      {'testcase_name': 'from_dir', 'input_dir': 'test_data/tex'},
      {'testcase_name': 'from_zip', 'input_dir': 'test_data/tex.zip'},
  )
  def test_merge_tex_files(self, input_dir):
    out_path_true = 'test_data/tex_arXiv_true'
    merged_files_true = [
        'figures/figure_included.tex',
        'figures/figure_included.tikz',
    ]

    # Make sure the folder does not exist, since we erase it in the test.
    if path.isdir(self.out_path):
      raise RuntimeError(
          'The folder {:s} should not exist.'.format(self.out_path)
      )

    arxiv_latex_cleaner.run_arxiv_cleaner({
        'input_folder': input_dir,
        'images_allowlist': {
            'images/im2_included.jpg': 200,
            'images/im3_included.png': 400,
        },
        'resize_images': True,
        'im_size': 100,
        'compress_pdf': False,
        'pdf_im_resolution': 500,
        'commands_to_delete': ['mytodo'],
        'commands_only_to_delete': ['red'],
        'if_exceptions': ['iffalt'],
        'environments_to_delete': ['mynote'],
        'use_external_tikz': 'ext_tikz',
        'keep_bib': False,
        'merge_tex_files': True,
    })

    # Checks the merged files are not copied to the output folder, and that the
    # set of files is otherwise the same as without merging.
    out_files = set(arxiv_latex_cleaner._list_all_files(self.out_path))
    out_files_true = set(
        arxiv_latex_cleaner._list_all_files(out_path_true)
    ) - set(merged_files_true)
    self.assertSetEqual(out_files, out_files_true)

    # Compares the contents of each file but the root file against the true
    # value.
    for f1 in out_files:
      if f1 != 'main.tex':
        self._compare_files(
            path.join(self.out_path, f1), path.join(out_path_true, f1)
        )

    # Checks the root file contains the contents of the merged files, and no
    # \input commands anymore.
    with open(path.join(self.out_path, 'main.tex'), encoding='utf-8') as f:
      main_content = f.read()
    self.assertNotIn('\\input{', main_content)
    self.assertNotIn('\\include{', main_content)
    for merged_file in merged_files_true:
      with open(path.join(out_path_true, merged_file), encoding='utf-8') as f:
        # The BOM at the beginning of a file is stripped when it is merged.
        merged_content_true = f.read().removeprefix('\ufeff')
      self.assertIn(merged_content_true, main_content)

  def tearDown(self):
    shutil.rmtree(self.out_path)
    super(IntegrationTests, self).tearDown()


class AgentFileTests(parameterized.TestCase):
  """Checks that AI coding agent config files are stripped from the output."""

  # A representative sample of files created by AI coding agents that should
  # never leak into an arXiv source bundle.
  AGENT_FILES = [
      'CLAUDE.md',
      'CLAUDE.local.md',
      'AGENTS.md',
      'AGENT.md',
      'GEMINI.md',
      'WARP.md',
      '.cursorrules',
      '.windsurfrules',
      '.mcp.json',
      '.claude/settings.json',
      '.claude/commands/foo.md',
      '.cursor/rules/style.mdc',
      '.gemini/settings.json',
      '.codex/config.toml',
      '.aider.chat.history.md',
      '.github/copilot-instructions.md',
  ]

  def setUp(self):
    super(AgentFileTests, self).setUp()
    self.in_path = tempfile.mkdtemp()
    self.out_path = self.in_path + '_arXiv'

  def _populate_input(self):
    # A minimal but valid paper that references nothing external.
    with open(path.join(self.in_path, 'main.tex'), 'w') as f:
      f.write('\\documentclass{article}\n\\begin{document}\nHi.\n'
              '\\end{document}\n')
    for rel_path in self.AGENT_FILES:
      full_path = path.join(self.in_path, rel_path)
      arxiv_latex_cleaner._create_dir_if_not_exists(path.dirname(full_path))
      with open(full_path, 'w') as f:
        f.write('agent instructions\n')

  def _run(self, keep_agent_files):
    arxiv_latex_cleaner.run_arxiv_cleaner({
        'input_folder': self.in_path,
        'images_allowlist': {},
        'resize_images': False,
        'im_size': 500,
        'compress_pdf': False,
        'pdf_im_resolution': 500,
        'commands_to_delete': [],
        'keep_bib': False,
        'keep_agent_files': keep_agent_files,
    })
    return set(arxiv_latex_cleaner._list_all_files(self.out_path))

  def test_agent_files_are_removed_by_default(self):
    self._populate_input()
    out_files = self._run(keep_agent_files=False)
    self.assertIn('main.tex', out_files)
    for rel_path in self.AGENT_FILES:
      self.assertNotIn(
          rel_path,
          out_files,
          '{:s} should have been removed.'.format(rel_path),
      )

  def test_agent_files_are_kept_with_flag(self):
    self._populate_input()
    out_files = self._run(keep_agent_files=True)
    # Root-level files are always copied; with the opt-out they must survive.
    self.assertIn('CLAUDE.md', out_files)
    self.assertIn('AGENTS.md', out_files)

  def test_referenced_agent_figures_follow_deletion_policy(self):
    self._populate_input()
    figures = ['.claude/plot.png', '.cursor/plot.pdf', 'figures/plot.png']
    for name in figures:
      full_path = path.join(self.in_path, name)
      arxiv_latex_cleaner._create_dir_if_not_exists(path.dirname(full_path))
      if name.endswith('.pdf'):
        shutil.copyfile('test_data/tex/ext_tikz/test1.pdf', full_path)
      else:
        Image.new('RGB', (4, 3), 'red').save(full_path)
    with open(path.join(self.in_path, 'main.tex'), 'w') as f:
      for name in figures:
        f.write(r'\includegraphics{' + name + '}\n')
    out_files = self._run(keep_agent_files=False)
    self.assertIn('figures/plot.png', out_files)
    self.assertNotIn('.claude/plot.png', out_files)
    self.assertNotIn('.cursor/plot.pdf', out_files)

    out_files = self._run(keep_agent_files=True)
    for name in figures:
      self.assertIn(name, out_files)

  def tearDown(self):
    shutil.rmtree(self.in_path, ignore_errors=True)
    shutil.rmtree(self.out_path, ignore_errors=True)
    super(AgentFileTests, self).tearDown()


if __name__ == '__main__':
  unittest.main()
