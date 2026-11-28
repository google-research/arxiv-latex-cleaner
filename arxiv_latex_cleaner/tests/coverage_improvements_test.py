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
"""Unit and CLI tests covering edge cases in arxiv_latex_cleaner."""

import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from absl.testing import parameterized
from PIL import Image

from arxiv_latex_cleaner import arxiv_latex_cleaner as cleaner


class ConditionalEdgeCasesTest(parameterized.TestCase):

  @parameterized.named_parameters(
      {
          'testcase_name': 'unmatched_else',
          'text': 'Hello \\else world\n',
          'expected_warning': 'unmatched \\else',
      },
      {
          'testcase_name': 'duplicate_else',
          'text': '\\iffalse a \\else b \\else c \\fi\n',
          'expected_warning': 'duplicate \\else',
      },
      {
          'testcase_name': 'unmatched_fi',
          'text': 'Hello \\fi world\n',
          'expected_warning': 'unmatched \\fi',
      },
      {
          'testcase_name': 'unclosed_iffalse',
          'text': '\\iffalse never closed\n',
          'expected_warning': 'unmatched \\iffalse',
      },
      {
          'testcase_name': 'unclosed_nested_in_else',
          'text': '\\iffalse a \\else \\iftrue b \\fi\n',
          'expected_warning': 'unmatched \\iffalse',
      },
  )
  def test_malformed_conditionals_warn_and_preserve_input(
      self, text, expected_warning
  ):
    stderr_buf = io.StringIO()
    with mock.patch.object(sys, 'stderr', stderr_buf):
      output = cleaner._simplify_conditional_blocks(text)
    self.assertEqual(output, text)
    self.assertIn(expected_warning, stderr_buf.getvalue())

  @parameterized.named_parameters(
      {
          'testcase_name': 'nested_iftrue_inside_iffalse_else',
          'text': '\\iffalse a\\else\\iftrue b\\else c\\fi\\fi\n',
          'expected': 'b\n',
      },
      {
          'testcase_name': 'nested_iffalse_inside_unknown_else',
          'text': '\\ifcustom a\\else\\iffalse b\\fi c\\fi\n',
          'expected': '\\ifcustom a\\else c\\fi\n',
      },
      {
          'testcase_name': 'non_constant_if_macro_comparison',
          'text': '\\if\\foo\\bar keep\\else alt\\fi\n',
          'expected': '\\if\\foo\\bar keep\\else alt\\fi\n',
      },
  )
  def test_nested_and_unknown_conditionals(self, text, expected):
    self.assertEqual(cleaner._simplify_conditional_blocks(text), expected)


class CommentsAndStrippingEdgeCasesTest(unittest.TestCase):

  def test_comment_immediately_after_url_is_removed(self):
    line = r'See \url{https://example.com/a%20b}% trailing comment' + '\n'
    self.assertEqual(
        cleaner._remove_comments_inline(line),
        r'See \url{https://example.com/a%20b}' + '\n',
    )

  def test_magic_bib_and_tex_comments_are_preserved(self):
    for directive in (
        '% !BIB program = biber\n',
        '% !TeX program = pdflatex\n',
        '%!BIB TS-program = biber\n',
    ):
      self.assertEqual(cleaner._remove_comments_inline(directive), directive)
    # Regular comments starting with '!' without BIB/TeX are still removed.
    self.assertEqual(cleaner._remove_comments_inline('% !regular comment\n'), '')

  def test_commented_out_verbatim_on_last_line_without_newline(self):
    text = 'Hello\n% \\begin{verbatim}\n% \\end{verbatim}'
    self.assertEqual(cleaner._remove_comments(text), 'Hello\n')

  def test_verbatim_after_double_backslash_percent_is_commented_out(self):
    text = (
        'Line break \\\\% \\begin{verbatim}\n'
        'normal % comment to strip\n'
        '\\begin{verbatim}\n'
        'code % keep me\n'
        '\\end{verbatim}\n'
    )
    expected = (
        'Line break \\\\%\n'
        'normal %\n'
        '\\begin{verbatim}\n'
        'code % keep me\n'
        '\\end{verbatim}\n'
    )
    self.assertEqual(cleaner._remove_comments(text), expected)

  def test_strip_tex_contents_with_comment_after_end_document(self):
    lines = [
        '\\begin{document}\n',
        'Body\n',
        '\\end{document} % trailing comment\n',
        'After document\n',
    ]
    self.assertEqual(
        cleaner._strip_tex_contents(lines, '\\end{document}'),
        lines[:3],
    )


class ImageAndPdfProcessingTest(unittest.TestCase):

  def test_resize_corrupt_image_falls_back_to_copy(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'src'
      dst = Path(tmp) / 'dst'
      src.mkdir()
      dst.mkdir()
      (src / 'corrupt.png').write_bytes(b'not a valid png image')

      with self.assertLogs(level='WARNING') as logs:
        out = cleaner._resize_and_copy_figure(
            filename='corrupt.png',
            origin_folder=str(src),
            destination_folder=str(dst),
            resize_image=True,
            image_size=100,
            compress_pdf=False,
            pdf_resolution=150,
            convert_png_to_jpg=False,
        )
      self.assertEqual(out, 'corrupt.png')
      self.assertEqual(
          (dst / 'corrupt.png').read_bytes(), b'not a valid png image'
      )
      self.assertTrue(any('Failed to process image' in m for m in logs.output))

  def test_png_to_jpg_corrupt_png_falls_back_to_copy(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'src'
      dst = Path(tmp) / 'dst'
      src.mkdir()
      dst.mkdir()
      (src / 'bad.png').write_bytes(b'corrupt png data')

      with self.assertLogs(level='WARNING') as logs:
        out = cleaner._resize_and_copy_figure(
            filename='bad.png',
            origin_folder=str(src),
            destination_folder=str(dst),
            resize_image=False,
            image_size=100,
            compress_pdf=False,
            pdf_resolution=150,
            convert_png_to_jpg=True,
        )
      self.assertEqual(out, 'bad.png')
      self.assertEqual((dst / 'bad.png').read_bytes(), b'corrupt png data')
      self.assertTrue(any('Failed to convert PNG' in m for m in logs.output))

  def test_png_to_jpg_transparent_rgba_composites_onto_white(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'src'
      dst = Path(tmp) / 'dst'
      src.mkdir()
      dst.mkdir()
      rgba = Image.new('RGBA', (16, 16), color=(0, 0, 0, 0))
      rgba.save(src / 'transparent.png', 'PNG')

      out = cleaner._resize_and_copy_figure(
          filename='transparent.png',
          origin_folder=str(src),
          destination_folder=str(dst),
          resize_image=False,
          image_size=100,
          compress_pdf=False,
          pdf_resolution=150,
          convert_png_to_jpg=True,
          png_quality=100,
      )
      self.assertEqual(out, 'transparent.jpg')
      with Image.open(dst / 'transparent.jpg') as converted:
        pixel = converted.getpixel((8, 8))
        # White background (not black (0, 0, 0)).
        self.assertGreater(min(pixel), 240)

  def test_png_to_jpg_verbose_small_and_large_threshold(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'src'
      dst = Path(tmp) / 'dst'
      src.mkdir()
      dst.mkdir()
      img = Image.new('RGB', (64, 64), color=(10, 20, 30))
      img.save(src / 'sample.png', 'PNG')

      # Small PNG (below threshold -> quality 100)
      with self.assertLogs(level='INFO') as logs_small:
        out_small = cleaner._resize_and_copy_figure(
            filename='sample.png',
            origin_folder=str(src),
            destination_folder=str(dst),
            resize_image=False,
            image_size=100,
            compress_pdf=False,
            pdf_resolution=150,
            convert_png_to_jpg=True,
            png_quality=80,
            png_size_threshold=10.0,
            verbose=True,
        )
      self.assertEqual(out_small, 'sample.jpg')
      self.assertTrue(
          any('Keeping original quality' in m for m in logs_small.output)
      )
      self.assertTrue((dst / 'sample.jpg').exists())

      # Large PNG (above threshold -> configured quality)
      with self.assertLogs(level='INFO') as logs_large:
        out_large = cleaner._resize_and_copy_figure(
            filename='sample.png',
            origin_folder=str(src),
            destination_folder=str(dst),
            resize_image=False,
            image_size=100,
            compress_pdf=False,
            pdf_resolution=150,
            convert_png_to_jpg=True,
            png_quality=75,
            png_size_threshold=0.0,
            verbose=True,
        )
      self.assertEqual(out_large, 'sample.jpg')
      self.assertTrue(any('quality 75' in m for m in logs_large.output))

  def test_update_image_references_noop_and_extensionless_and_list(self):
    # No-op when filename unchanged
    contents = {'main.tex': '\\includegraphics{fig.png}\n'}
    self.assertIsNone(
        cleaner._update_image_references(contents, 'fig.png', 'fig.png')
    )
    self.assertEqual(contents['main.tex'], '\\includegraphics{fig.png}\n')

    # Extensionless reference (Pattern 2) with list-format content + logging
    list_contents = {
        'main.tex': ['\\begin{figure}\n', '\\includegraphics{images/fig}\n']
    }
    with self.assertLogs(level='INFO') as logs:
      updated = cleaner._update_image_references(
          list_contents, 'images/fig.png', 'images/fig.jpg', verbose=True
      )
    self.assertIsInstance(updated['main.tex'], list)
    self.assertIn('images/fig.jpg', '\n'.join(updated['main.tex']))
    self.assertTrue(any('Applied pattern 2' in m for m in logs.output))

  def test_resize_pdf_figure_handles_timeout(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'src'
      dst = Path(tmp) / 'dst'
      src.mkdir()
      dst.mkdir()
      original = b'%PDF-1.4 original'
      (src / 'fig.pdf').write_bytes(original)
      with mock.patch.object(
          subprocess, 'run',
          side_effect=subprocess.TimeoutExpired(cmd=['gs'], timeout=1),
      ) as run:
        with self.assertLogs(level='WARNING') as logs:
          cleaner._resize_pdf_figure(
              'fig.pdf', str(src), str(dst), 150, timeout=1
          )
      run.assert_called_once()
      self.assertEqual(run.call_args.kwargs['timeout'], 1)
      self.assertTrue(any('copying original' in msg for msg in logs.output))
      self.assertEqual((dst / 'fig.pdf').read_bytes(), original)


class FileHandlingAndMergeEdgeCasesTest(unittest.TestCase):

  def test_referenced_support_files_skips_empty_and_macro_entries(self):
    tex = r'\usepackage{local/my_pkg, , \dynamicpkg}'
    self.assertEqual(
        cleaner._referenced_latex_support_files(tex),
        {'local/my_pkg.sty'},
    )

  def test_add_root_tex_files_preserves_unreferenced_root_tex(self):
    splits = {
        'tex_in_root': ['main.tex', 'supplement.tex'],
        'tex_to_copy': ['main.tex'],
    }
    cleaner._add_root_tex_files(splits)
    self.assertEqual(splits['tex_to_copy'], ['main.tex', 'supplement.tex'])

  def test_merge_tex_files_default_merged_files_argument(self):
    tex_contents = {
        'main.tex': 'A\n\\input{sub}\nB\n',
        'sub.tex': 'SUB\n',
    }
    merged = cleaner._merge_tex_files('main.tex', tex_contents)
    self.assertEqual(merged, 'A\nSUB\n\nB\n')

  def _base_params(self, input_folder):
    return {
        'input_folder': str(input_folder),
        'images_allowlist': {},
        'resize_images': False,
        'im_size': 500,
        'compress_pdf': False,
        'pdf_im_resolution': 500,
        'commands_to_delete': [],
        'commands_only_to_delete': [],
        'environments_to_delete': [],
        'verbatim_environments': [],
        'if_exceptions': [],
        'keep_bib': False,
        'keep_agent_files': False,
        'merge_tex_files': False,
        'use_external_tikz': None,
        'svg_inkscape': None,
        'patterns_and_insertions': [],
        'paths_to_keep': [],
        'convert_png_to_jpg': False,
        'png_quality': 50,
        'png_size_threshold': 0.5,
        'verbose': False,
    }

  def test_split_all_files_with_svg_inkscape_option(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp)
      (root / 'main.tex').write_text('\\begin{document}\\end{document}\n')
      svg_dir = root / 'svg-inkscape'
      svg_dir.mkdir()
      (svg_dir / 'diagram_svg-tex.pdf').write_bytes(b'%PDF-1.4')

      params = self._base_params(root)
      params['to_delete'] = []
      params['figures_to_copy_if_referenced'] = [r'\.pdf$']
      params['svg_inkscape'] = 'svg-inkscape'

      splits = cleaner._split_all_files(params)
      self.assertEqual(
          splits['svg_inkscape'], ['svg-inkscape/diagram_svg-tex.pdf']
      )

  def test_external_cache_paths_are_literal_project_directories(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp)
      for name in (
          'cache[1]/plot.pdf',
          'cache[1]/nested/plot-tex.pdf_tex',
          'cache1/plot.pdf',
          'old/cache[1]/plot.pdf',
          'cache[1]-backup/plot.pdf',
      ):
        filename = root / name
        filename.parent.mkdir(parents=True, exist_ok=True)
        filename.write_bytes(b'fixture')

      params = self._base_params(root)
      params['to_delete'] = []
      params['figures_to_copy_if_referenced'] = [r'\.pdf$']
      params['use_external_tikz'] = './cache[1]/'
      params['svg_inkscape'] = 'cache[1]'
      splits = cleaner._split_all_files(params)
      for key in ('external_tikz_figures', 'svg_inkscape'):
        self.assertCountEqual(
            splits[key],
            ['cache[1]/plot.pdf', 'cache[1]/nested/plot-tex.pdf_tex'],
        )

  def test_external_cache_directory_does_not_match_sibling_prefix(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp)
      for name in ('cache/plot.pdf', 'cache-backup/plot.pdf',
                   'nested/cache/plot.pdf', 'oldcache/plot.pdf'):
        filename = root / name
        filename.parent.mkdir(parents=True, exist_ok=True)
        filename.write_bytes(b'fixture')
      params = self._base_params(root)
      params['to_delete'] = []
      params['figures_to_copy_if_referenced'] = [r'\.pdf$']
      params['use_external_tikz'] = 'cache'
      params['svg_inkscape'] = './cache'
      splits = cleaner._split_all_files(params)
      for key in ('external_tikz_figures', 'svg_inkscape'):
        self.assertEqual(splits[key], ['cache/plot.pdf'])

  def test_tikz_replacement_uses_configured_cache_not_backup(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'paper'
      src.mkdir()
      for directory in ('cache', 'cache-backup'):
        (src / directory).mkdir()
        (src / directory / 'plot.pdf').write_bytes(b'%PDF-1.4\n')
      (src / 'main.tex').write_text(
          '\\tikzsetnextfilename{plot}\n'
          '\\begin{tikzpicture}\n'
          '\\node{original};\n'
          '\\end{tikzpicture}\n',
          encoding='utf-8',
      )
      params = self._base_params(src)
      params['use_external_tikz'] = './cache/'
      cleaner.run_arxiv_cleaner(params)
      output = Path(str(src) + '_arXiv')
      self.assertIn(
          r'\includegraphics{cache/plot.pdf}',
          (output / 'main.tex').read_text(),
      )
      self.assertTrue((output / 'cache/plot.pdf').is_file())
      self.assertFalse((output / 'cache-backup/plot.pdf').exists())

  def test_end_to_end_png_to_jpg_verbose_rewrites_tex(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'paper'
      src.mkdir()
      (src / 'main.tex').write_text(
          '\\documentclass{article}\n'
          '\\begin{document}\n'
          '\\includegraphics{pic.png}\n'
          '\\end{document}\n',
          encoding='utf-8',
      )
      Image.new('RGB', (32, 32), color=(255, 0, 0)).save(src / 'pic.png', 'PNG')

      params = self._base_params(src)
      params['convert_png_to_jpg'] = True
      params['verbose'] = True

      with self.assertLogs(level='INFO') as logs:
        cleaner.run_arxiv_cleaner(params)

      out_dir = Path(str(src) + '_arXiv')
      self.assertTrue((out_dir / 'pic.jpg').exists())
      self.assertIn('pic.jpg', (out_dir / 'main.tex').read_text('utf-8'))
      self.assertTrue(
          any('Updated 1 image references' in m for m in logs.output)
      )

  def test_anc_folder_is_preserved_verbatim_excluding_junk(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'paper'
      src.mkdir()
      (src / 'main.tex').write_text(
          '\\documentclass{article}\n'
          '\\begin{document}\n'
          'Hello.\n'
          '\\end{document}\n',
          encoding='utf-8',
      )
      anc_dir = src / 'anc'
      anc_sub = anc_dir / 'data'
      anc_sub.mkdir(parents=True)
      (anc_dir / 'README.txt').write_text('ancillary readme\n', encoding='utf-8')
      (anc_sub / 'results.csv').write_text('a,b\n1,2\n', encoding='utf-8')
      (anc_dir / 'script.py').write_text('# comment kept\n', encoding='utf-8')
      (anc_dir / '.DS_Store').write_bytes(b'junk')

      cleaner.run_arxiv_cleaner(self._base_params(src))

      out_dir = Path(str(src) + '_arXiv')
      self.assertEqual(
          (out_dir / 'anc' / 'README.txt').read_text('utf-8'),
          'ancillary readme\n',
      )
      self.assertEqual(
          (out_dir / 'anc' / 'data' / 'results.csv').read_text('utf-8'),
          'a,b\n1,2\n',
      )
      self.assertEqual(
          (out_dir / 'anc' / 'script.py').read_text('utf-8'),
          '# comment kept\n',
      )
      self.assertFalse((out_dir / 'anc' / '.DS_Store').exists())


class CliEndToEndTest(unittest.TestCase):

  def test_cli_help_exits_zero(self):
    result = subprocess.run(
        [sys.executable, '-m', 'arxiv_latex_cleaner', '--help'],
        capture_output=True,
        text=True,
        check=False,
    )
    self.assertEqual(result.returncode, 0)
    self.assertIn('arxiv_latex_cleaner@', result.stdout)
    self.assertIn('--merge_tex_files', result.stdout)
    self.assertIn('--keep_agent_files', result.stdout)

  def test_cli_cleans_project_directory(self):
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / 'paper'
      src.mkdir()
      (src / 'main.tex').write_text(
          '\\documentclass{article}\n'
          '% secret comment\n'
          '\\begin{document}\n'
          'Hello \\todo{remove me} world.\n'
          '\\end{document}\n',
          encoding='utf-8',
      )
      (src / 'CLAUDE.md').write_text('private agent notes\n', encoding='utf-8')

      result = subprocess.run(
          [
              sys.executable,
              '-m',
              'arxiv_latex_cleaner',
              str(src),
              '--commands_to_delete',
              'todo',
          ],
          capture_output=True,
          text=True,
          check=False,
      )
      self.assertEqual(result.returncode, 0, msg=result.stderr)

      out_dir = Path(str(src) + '_arXiv')
      cleaned = (out_dir / 'main.tex').read_text(encoding='utf-8')
      self.assertNotIn('secret comment', cleaned)
      self.assertNotIn('\\todo', cleaned)
      self.assertIn('Hello', cleaned)
      self.assertFalse((out_dir / 'CLAUDE.md').exists())


if __name__ == '__main__':
  unittest.main()
