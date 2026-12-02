#!/usr/bin/env python3
"""删除动画职位字段中同一文本块内以顿号或逗号分隔的重复纯人名，输出 wikiBatch CSV。"""

import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

from find_nested_positions import DEFAULT_POSITIONS, load_positions


FIELD = re.compile(r'^(\|\s*([^=\r\n]+?)\s*=\s*)([^\r\n]*)(\r?\n?)$')
BRACKET_PAIRS = {
    '（': '）', '(': ')', '[': ']', '［': '］', '【': '】', '〔': '〕',
    '｛': '｝', '{': '}', '「': '」', '『': '』', '《': '》', '〈': '〉', '｢': '｣',
}
CLOSERS = set(BRACKET_PAIRS.values())
BLOCK_SEPARATORS = set('；;/／|→＆&×＋+')
ITEM_SEPARATORS = set('、，,')
SLASH_BOUNDARIES = '/／' + ''.join(BRACKET_PAIRS) + ''.join(CLOSERS) + ''.join(ITEM_SEPARATORS)


def plain_name(value):
    name = value.strip()
    return (2 <= len(name) <= 8
            and any(unicodedata.name(char, '').startswith('CJK UNIFIED IDEOGRAPH') for char in name)
            and all(unicodedata.category(char)[0] == 'L' or char.isspace() for char in name))


def bracket_spans(text):
    spans = []
    stack = []
    for index, char in enumerate(text):
        if char in BRACKET_PAIRS:
            stack.append((index, char))
        elif char in CLOSERS and stack and BRACKET_PAIRS[stack[-1][1]] == char:
            open_index, _ = stack.pop()
            if not stack:
                spans.append((open_index, index, True))
    if stack:
        spans.append((stack[0][0], len(text) - 1, False))
    return spans


def is_separator(text, index, separators):
    char = text[index]
    if char not in separators:
        return False
    if char not in '/／':
        return True
    before = text[index - 1] if index else ''
    after = text[index + 1] if index + 1 < len(text) else ''
    return (not before or not after or before.isspace() or after.isspace()
            or before in SLASH_BOUNDARIES or after in SLASH_BOUNDARIES)


def split_outside(text, separators):
    spans = bracket_spans(text)
    pieces = []
    found = []
    start = 0
    index = 0
    span_index = 0
    while index < len(text):
        if span_index < len(spans) and index == spans[span_index][0]:
            index = spans[span_index][1] + 1
            span_index += 1
            continue
        if is_separator(text, index, separators):
            pieces.append(text[start:index])
            found.append(text[index])
            start = index + 1
        index += 1
    pieces.append(text[start:])
    return pieces, found


def has_label(value):
    spans = bracket_spans(value)
    prefix = value[:spans[0][0]] if spans else value
    return '：' in prefix or ':' in prefix


def process_brackets(text):
    spans = bracket_spans(text)
    if not spans:
        return text
    parts = []
    previous = 0
    for start, end, closed in spans:
        parts.append(text[previous:start])
        parts.append(text[start])
        inner_end = end if closed else end + 1
        parts.append(dedupe_value(text[start + 1:inner_end]))
        if closed:
            parts.append(text[end])
        previous = end + 1
    parts.append(text[previous:])
    return ''.join(parts)


def dedupe_block(block):
    items, separators = split_outside(block, ITEM_SEPARATORS)
    seen = set()
    kept = []
    for index, item in enumerate(items):
        item = process_brackets(item)
        if has_label(item):
            seen.clear()
        if plain_name(item):
            if item in seen:
                continue
            seen.add(item)
        kept.append((index, item))
    parts = []
    for position, (index, item) in enumerate(kept):
        if position:
            parts.append(separators[index - 1])
        parts.append(item)
    return ''.join(parts)


def dedupe_value(value):
    blocks, separators = split_outside(value, BLOCK_SEPARATORS)
    parts = []
    for index, block in enumerate(blocks):
        if index:
            parts.append(separators[index - 1])
        parts.append(dedupe_block(block))
    return ''.join(parts)


def dedupe_infobox(infobox, positions):
    lines = []
    changed = False
    for line in infobox.splitlines(keepends=True):
        match = FIELD.match(line)
        if match and match.group(2).strip() in positions:
            value = dedupe_value(match.group(3))
            if value != match.group(3):
                line = match.group(1) + value + match.group(4)
                changed = True
        lines.append(line)
    return ''.join(lines) if changed else None


def main():
    parser = argparse.ArgumentParser(description='删除动画职位字段内同一文本块中重复的纯人名，输出 id,infobox CSV')
    parser.add_argument('archive', nargs='?', default='bangumi_archive/subject.jsonlines', help='Archive subject.jsonlines 路径')
    parser.add_argument('--positions', type=Path, default=DEFAULT_POSITIONS, help='bgq 生成的 staff_data.go 路径')
    parser.add_argument('--out', default='duplicate_staff_names.csv', help='输出 CSV 路径')
    args = parser.parse_args()

    positions = load_positions(args.positions)
    count = 0
    with open(args.archive, encoding='utf-8') as source, open(args.out, 'w', encoding='utf-8', newline='') as output:
        writer = csv.writer(output)
        writer.writerow(['id', 'infobox'])
        for line in source:
            subject = json.loads(line)
            if subject.get('type') != 2:
                continue
            updated = dedupe_infobox(subject.get('infobox') or '', positions)
            if updated is not None:
                writer.writerow([subject['id'], updated])
                count += 1
    print(f'修改 {count} 个动画条目 → {args.out}', file=sys.stderr)


if __name__ == '__main__':
    main()
