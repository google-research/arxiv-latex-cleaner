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
"""Regression tests for source files referenced through the import package."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner


class ImportedTexTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _write(self, name, text):
    path = self.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')

  def _run(self, *args):
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments([str(self.root), *args])
    )

  def test_unbraced_input_without_extension_is_retained(self):
    self._write('main.tex', '\\input sections/part\n')
    self._write('sections/part.tex', 'Part')
    self._write('other/part.tex', 'Unused')
    self._run()
    self.assertTrue((self.output / 'sections/part.tex').is_file())
    self.assertFalse((self.output / 'other/part.tex').exists())
    self.assertIn(
        '\\input sections/part', (self.output / 'main.tex').read_text()
    )

  def test_unbraced_input_chain_with_relative_prefix(self):
    self._write('main.tex', '\\input ./sections/part\n')
    self._write('sections/part.tex', '\\input sections/nested/details\n')
    self._write('sections/nested/details.tex', 'Details')
    self._run()
    self.assertTrue((self.output / 'sections/part.tex').is_file())
    self.assertTrue((self.output / 'sections/nested/details.tex').is_file())

  def test_unbraced_input_in_import_context(self):
    self._write('main.tex', r'\import{sections/}{part}')
    self._write('sections/part.tex', '\\input details\n')
    self._write('sections/details.tex', 'Details')
    self._write('other/details.tex', 'Unused')
    self._run()
    self.assertTrue((self.output / 'sections/details.tex').is_file())
    self.assertFalse((self.output / 'other/details.tex').exists())

  def test_merge_retains_source_still_used_by_unbraced_input(self):
    self._write(
        'main.tex',
        '\\input{sections/part}\n\\input sections/part\n',
    )
    self._write('sections/part.tex', 'Part\n')
    self._run('--merge_tex_files')
    output = (self.output / 'main.tex').read_text()
    self.assertIn('Part', output)
    self.assertIn('\\input sections/part', output)
    self.assertTrue((self.output / 'sections/part.tex').is_file())

  def test_merge_retains_dependencies_of_unbraced_input(self):
    self._write(
        'main.tex',
        '\\input{sections/details}\n\\input sections/part\n',
    )
    self._write('sections/part.tex', '\\input{sections/details}\n')
    self._write('sections/details.tex', 'Details\n')
    self._run('--merge_tex_files')
    self.assertTrue((self.output / 'sections/part.tex').is_file())
    self.assertTrue((self.output / 'sections/details.tex').is_file())

  def test_input_like_control_word_does_not_reference_file(self):
    self._write('main.tex', '\\inputsections/unused\n')
    self._write('sections/unused.tex', 'Unused')
    self._run()
    self.assertFalse((self.output / 'sections/unused.tex').exists())

  def test_import_and_nested_subimport(self):
    self._write('main.tex', r'\import{sections/}{part.tex}')
    self._write('sections/part.tex', r'\subimport{appendix/}{details}')
    self._write('sections/appendix/details.tex', r'\input{extra}')
    self._write('sections/appendix/extra.tex', 'Extra text')
    self._write('other/part.tex', 'Unused')
    self._write('other/details.tex', 'Unused')
    self._run()
    for name in (
        'sections/part.tex',
        'sections/appendix/details.tex',
        'sections/appendix/extra.tex',
    ):
      self.assertTrue((self.output / name).is_file(), name)
    self.assertFalse((self.output / 'other/part.tex').exists())
    self.assertFalse((self.output / 'other/details.tex').exists())
    self.assertIn(
        r'\import{sections/}{part.tex}',
        (self.output / 'main.tex').read_text(),
    )

  def test_import_aliases_and_separated_arguments(self):
    self._write(
        'main.tex',
        '\\inputfrom {./sections/} % note\n {part}\n'
        '\\includefrom{sections/}{extra.tex}\n',
    )
    self._write('sections/part.tex', 'Part')
    self._write('sections/extra.tex', 'Extra')
    self._run()
    self.assertTrue((self.output / 'sections/part.tex').is_file())
    self.assertTrue((self.output / 'sections/extra.tex').is_file())

  def test_import_prefix_is_directory_argument(self):
    self._write('main.tex', r'\import{sections/}{nested/part}')
    self._write('sections/nested/part.tex', r'\subimport{appendix/}{details}')
    self._write('sections/appendix/details.tex', 'Correct')
    self._write('sections/nested/appendix/details.tex', 'Wrong')
    self._run()
    self.assertTrue((self.output / 'sections/appendix/details.tex').is_file())
    self.assertFalse(
        (self.output / 'sections/nested/appendix/details.tex').exists()
    )

  def test_merge_preserves_files_also_imported(self):
    self._write(
        'main.tex', r'\input{sections/part} \import{sections/}{part}'
    )
    self._write('sections/part.tex', 'Part')
    self._run('--merge_tex_files')
    output = (self.output / 'main.tex').read_text()
    self.assertIn('Part', output)
    self.assertIn(r'\import{sections/}{part}', output)
    self.assertTrue((self.output / 'sections/part.tex').is_file())

  def test_import_cycles_and_project_escape(self):
    self._write('main.tex', r'\import{sections/}{part}')
    self._write(
        'sections/part.tex',
        r'\subimport{./}{part} \import{../outside/}{hidden.tex}',
    )
    self._write('outside/hidden.tex', 'Not referenced inside the project')
    self._run()
    self.assertTrue((self.output / 'sections/part.tex').is_file())
    self.assertFalse((self.output / 'outside/hidden.tex').exists())


if __name__ == '__main__':
  unittest.main()
