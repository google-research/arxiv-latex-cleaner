# coding=utf-8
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
"""Tests for moving the output files to the root folder."""
"""Moves the files of a cleaned project to its root folder."""

import collections
import logging
import os
import posixpath

import regex

from .file_ops import _list_all_files
from .tex_cleaning import VERBATIM_ENVIRONMENTS, _find_verbatim_environments

_GRAPHICS = ('.pdf', '.png', '.jpg', '.jpeg', '.eps')
_CONVERTED_EPS = '-eps-converted-to.pdf'

# Commands whose argument is rewritten, with the extensions it can omit.
_COMMANDS = {
    'input': ('.tex',),
    'include': ('.tex',),
    'includeonly': ('.tex',),
    'includegraphics': _GRAPHICS,
    'begin{overpic}': _GRAPHICS,
    'includepdf': ('.pdf',),
    'usepackage': ('.sty',),
    'RequirePackage': ('.sty',),
    'documentclass': ('.cls',),
    'LoadClass': ('.cls',),
    'bibliographystyle': ('.bst',),
    'bibliography': ('.bib',),
    'addbibresource': (),
    'lstinputlisting': (),
    'verbatiminput': (),
    'VerbatimInput': (),
}
_LIST_COMMANDS = {
    'includeonly', 'usepackage', 'RequirePackage', 'bibliography'
}
_SOURCE_EXTENSIONS = (
    '.tex', '.ltx', '.sty', '.cls', '.clo', '.def', '.bbl', '.tikz', '.pgf',
    '.pdf_tex', '.txt',
)

_GAP = r'[\s%]*'
_GROUP = r'(?P<group>\{(?:[^{}]|(?&group))*\})'
_REFERENCE = regex.compile(
    r'\\verb\*?(?P<delimiter>[^\sA-Za-z*]).*?(?P=delimiter)'
    r'|(?P<head>\\(?P<command>'
    + '|'.join(regex.escape(command) for command in _COMMANDS)
    + rf')\*?(?:{_GAP}\[(?:[^\[\]{{}}]|{_GROUP})*\])*{_GAP}'
    r'\{)(?P<argument>(?:[^{}]|(?&group))*)\}'
)
_GRAPHICSPATH = regex.compile(
    rf'\\graphicspath{_GAP}\{{(?P<paths>(?:{_GAP}\{{[^{{}}]*\}})*)'
)
# These resolve paths against the folder of the file that contains them.
_RELATIVE_IMPORT = regex.compile(
    r'\\(?:(?:sub)?(?:import|inputfrom|includefrom)|subfile(?:include)?)\*?'
    + _GAP + r'\{'
)


def _flat(path):
  return path.replace('/', '_')


def _stem(path):
  if path.endswith(_CONVERTED_EPS):
    return path[: -len(_CONVERTED_EPS)]
  return posixpath.splitext(path)[0]


def _clean_path(path):
  """Normalizes a literal path. Returns None if it cannot be resolved."""
  path = path.strip('\n\t %"')
  if not path or regex.search(r'[\\#{}]', path) or posixpath.isabs(path):
    return None
  path = posixpath.normpath(path)
  return None if path.startswith('..') else path


def _names(match):
  argument = match.group('argument')
  if match.group('command') in _LIST_COMMANDS:
    return argument.split(',')
  return [argument]


class _Flattener:
  """Decides which files can move, and rewrites the references to them.

  A file moves only if every mention of its path is the argument of a command
  in _COMMANDS. Anything else (custom macros, paths built with macros, the path
  in running text) keeps the file where it is, so the paper still compiles.
  """

  def __init__(self, files, sources, verbatim_environments=()):
    self.files = [fn for fn in files if not fn.startswith('anc/')]
    self.sources = sources
    self.environments = list(VERBATIM_ENVIRONMENTS) + list(
        verbatim_environments
    )
    self.graphics_directories = {
        directory + '/'
        for text in sources.values()
        for match in _GRAPHICSPATH.finditer(text)
        for path in regex.findall(r'\{([^{}]*)\}', match.group('paths'))
        if (directory := _clean_path(path)) not in (None, '.')
    }
    self.to_move = self._find_files_to_move()

  def _substitute(self, pattern, replace, text):
    """Applies regex.sub to the parts of 'text' that are not verbatim."""
    pieces = []
    position = 0
    for match in _find_verbatim_environments(text, self.environments):
      pieces.append(pattern.sub(replace, text[position : match.start()]))
      pieces.append(match.group(0))
      position = match.end()
    pieces.append(pattern.sub(replace, text[position:]))
    return ''.join(pieces)

  def _resolve(self, command, name):
    """Returns the paths 'name' can stand for, with the files each one matches."""
    path = _clean_path(name)
    if path is None:
      return {}
    extensions = _COMMANDS[command]
    prefixes = {''}
    if extensions is _GRAPHICS:
      prefixes |= self.graphics_directories
    resolved = {}
    for prefix in prefixes:
      full = posixpath.normpath(prefix + path)
      targets = set()
      for fn in self.files:
        root, extension = posixpath.splitext(fn)
        if (
            fn == full
            or (root == full and extension.lower() in extensions)
            or (
                # A PDF made from an EPS figure has to stay next to it.
                fn.endswith(_CONVERTED_EPS)
                and extensions is _GRAPHICS
                and full in (_stem(fn), _stem(fn) + '.eps')
            )
        ):
          targets.add(fn)
      if targets:
        resolved[full] = targets
    return resolved

  def _possible_targets(self, command, name):
    """Returns the files that an unresolved 'name' may refer to."""
    name = regex.sub(r'^(?:\.\.?/)+', '', name.strip('\n\t %"'))
    parts = regex.split(r'\\[A-Za-z@]+\s*|#+\d|[{}]', name)
    if not any(parts):
      return set()
    extensions = '|'.join(regex.escape(ext) for ext in _COMMANDS[command])
    pattern = regex.compile(
        r'(?:.*/)?' + '.*'.join(regex.escape(part) for part in parts)
        + rf'(?:{extensions})?',
        regex.IGNORECASE,
    )
    return {fn for fn in self.files if pattern.fullmatch(fn)}

  def _find_files_to_move(self):
    references = []
    blocked = set()
    remaining = []

    def collect(match):
      command = match.group('command')
      if command is None:
        return match.group(0)
      for name in _names(match):
        resolved = self._resolve(command, name)
        references.extend(resolved.values())
        if len(resolved) > 1:
          # The same name is in several \graphicspath folders.
          blocked.update(*resolved.values())
        elif not resolved:
          blocked.update(self._possible_targets(command, name))
          remaining.append(name)
      return match.group('head')

    for text in self.sources.values():
      remaining.append(self._substitute(_REFERENCE, collect, text))
    remaining = '\n'.join(remaining)
    if '\\currfile' in remaining:
      # The currfile package prints file names, often as part of a label.
      blocked.update(fn for fn in self.files if fn.endswith('.tex'))

    # Different files can end up with the same name, as a/b_c and a_b/c do.
    stems = collections.defaultdict(set)
    for fn in self.files:
      stems[_flat(_stem(fn)).casefold()].add(_stem(fn))
    nested = {fn for fn in self.files if '/' in fn}
    for fn in nested:
      stem = _stem(fn)
      mentions = [regex.escape(stem) + r'(?![\w-])'] + [
          # Without its folder, a name is only a path as a whole argument.
          r'\{\s*' + regex.escape(stem[len(directory):]) + r'(?:\.\w+)?\s*\}'
          for directory in self.graphics_directories
          if stem.startswith(directory)
      ]
      if len(stems[_flat(stem).casefold()]) > 1 or regex.search(
          '|'.join(mentions), remaining
      ):
        blocked.add(fn)

    # The files that one reference can mean have to move, or stay, together.
    changed = True
    while changed:
      changed = False
      for targets in references:
        targets = targets & nested
        if targets & blocked and not targets <= blocked:
          blocked |= targets
          changed = True
    return (nested & set().union(*references)) - blocked

  def rewrite(self, text):
    """Returns 'text' with the references to the moved files updated."""

    def replace_name(command, name):
      for path, targets in self._resolve(command, name).items():
        if targets & self.to_move:
          return name.replace(name.strip('\n\t %"'), _flat(path))
      return name

    def replace_reference(match):
      command = match.group('command')
      if command is None:
        return match.group(0)
      names = [replace_name(command, name) for name in _names(match)]
      return match.group('head') + ','.join(names) + '}'

    return self._substitute(_REFERENCE, replace_reference, text)


def _flatten_output_folder(folder, verbatim_environments=()):
  """Moves the referenced files in the subfolders of 'folder' to its root.

  figures/plot.pdf becomes figures_plot.pdf. Returns the new name of each file
  that moved.
  """
  files = [
      posixpath.normpath(fn.replace(os.sep, '/'))
      for fn in _list_all_files(folder)
  ]
  sources = {}
  for fn in files:
    if fn.endswith(_SOURCE_EXTENSIONS) and not fn.startswith('anc/'):
      # Style files are not always UTF-8. Keep the bytes that are not.
      with open(
          os.path.join(folder, fn),
          encoding='utf-8', errors='surrogateescape', newline='',
      ) as fp:
        sources[fn] = fp.read()

  if any(
      _RELATIVE_IMPORT.search(text)
      for fn, text in sources.items() if fn.endswith('.tex')
  ):
    logging.warning(
        'Not flattening: the import and subfiles packages need the folders.'
    )
    return {}

  flattener = _Flattener(files, sources, verbatim_environments)
  for fn, text in sources.items():
    new_text = flattener.rewrite(text)
    if new_text != text:
      with open(
          os.path.join(folder, fn), 'w',
          encoding='utf-8', errors='surrogateescape', newline='',
      ) as fp:
        fp.write(new_text)

  moved = {fn: _flat(fn) for fn in sorted(flattener.to_move)}
  for old, new in moved.items():
    os.rename(os.path.join(folder, old), os.path.join(folder, new))
  for path, _, _ in os.walk(folder, topdown=False):
    if not os.listdir(path):
      os.rmdir(path)

  kept = [fn for fn in flattener.files if '/' in fn and fn not in moved]
  if kept:
    logging.warning(
        'Not flattened, as not every reference to them could be updated: %s',
        ', '.join(sorted(kept)),
    )
  return moved
