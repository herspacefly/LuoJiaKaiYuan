"""Extract bounded text from staged files without rendering or executing them."""
from io import BytesIO
from pathlib import PurePath
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from c03.app import BoundaryError

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TEXT = 128_000
CHUNK = 8_000
MAX_XML_TOTAL = 768 * 1024
OFFICE = {'.docx', '.xlsx', '.pptx'}
BINARY = {
    '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.svgz', '.webp', '.zip', '.gz',
    '.mp4', '.wav', '.exe', '.bin', '.doc', '.xls', '.ppt',
}


def visible_text(data):
    encodings = ('utf-16',) if data.startswith((b'\xff\xfe', b'\xfe\xff')) else ('utf-8-sig', 'gb18030')
    for encoding in encodings:
        try:
            text = data.decode(encoding)
        except UnicodeError:
            continue
        if all(char >= ' ' or char in '\t\r\n' for char in text):
            return text
    raise BoundaryError('ATTACHMENT_UNSUPPORTED', 422)


def local_name(element):
    return element.tag.rsplit('}', 1)[-1]


def values(element, name):
    return [child.text or '' for child in element.iter() if local_name(child) == name]


def bounded_join(parts, separator):
    result, remaining = [], MAX_TEXT + 1
    for part in parts:
        if result:
            result.append(separator[:remaining])
            remaining -= len(separator)
        if remaining <= 0:
            break
        result.append(part[:remaining])
        remaining -= len(part)
        if remaining <= 0:
            break
    return ''.join(result)


def xml_reader(archive):
    used = 0

    def read(name):
        nonlocal used
        info = archive.getinfo(name)
        remaining = MAX_XML_TOTAL - used
        if info.file_size > remaining:
            raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
        with archive.open(info) as stream:
            raw = stream.read(remaining + 1)
        if len(raw) > remaining:
            raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
        used += len(raw)
        text = visible_text(raw)
        if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
            raise BoundaryError('ATTACHMENT_UNSUPPORTED', 422)
        parser = ElementTree.XMLPullParser(events=('start', 'end'))
        depth, count, root = 0, 0, None
        for offset in range(0, len(text), 4096):
            parser.feed(text[offset:offset + 4096])
            for event, element in parser.read_events():
                if event == 'start':
                    depth += 1
                    count += 1
                    if depth == 1:
                        root = element
                    if depth > 64 or count > 30_000:
                        raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
                else:
                    depth -= 1
        parser.close()
        return root

    return read


def sheet_text(sheet, shared):
    for row in sheet.iter():
        if local_name(row) != 'row':
            continue
        cells = []
        for cell in row:
            value = next(iter(values(cell, 'v')), '')
            if cell.get('t') == 's':
                value = shared[int(value)] if 0 < len(value) <= 6 and value.isdecimal() and int(value) < len(shared) else ''
            if cell.get('t') == 'inlineStr':
                value = ''.join(values(cell, 't'))
            cells.append(value)
        yield bounded_join(cells, '\t')


def office_text(suffix, data):
    try:
        with ZipFile(BytesIO(data)) as archive:
            names = archive.namelist()
            if len(names) > 512 or len(set(names)) != len(names):
                raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
            read = xml_reader(archive)
            if suffix == '.docx':
                document = read('word/document.xml')
                return bounded_join((''.join(values(item, 't')) for item in document.iter()
                                     if local_name(item) == 'p'), '\n')
            if suffix == '.pptx':
                slides = sorted((name for name in names if re.fullmatch(r'ppt/slides/slide\d+\.xml', name)),
                                key=lambda name: int(re.search(r'\d+', name)[0]))
                if not 1 <= len(slides) <= 16:
                    raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
                return bounded_join(('\n'.join(values(read(slide), 't')) for slide in slides), '\n\n')
            sheets = sorted((name for name in names if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', name)),
                            key=lambda name: int(re.search(r'\d+', name)[0]))
            if not 1 <= len(sheets) <= 16:
                raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
            shared = []
            if 'xl/sharedStrings.xml' in names:
                shared = [''.join(values(item, 't')) for item in read('xl/sharedStrings.xml')
                          if local_name(item) == 'si']
            return bounded_join((bounded_join(sheet_text(read(sheet), shared), '\n') for sheet in sheets), '\n\n')
    except (BadZipFile, KeyError, ValueError, OverflowError, OSError, ElementTree.ParseError,
            RuntimeError, NotImplementedError):
        raise BoundaryError('ATTACHMENT_UNSUPPORTED', 422) from None


def extract_text(name, data, offset):
    if len(data) > MAX_FILE_BYTES:
        raise BoundaryError('ATTACHMENT_CONTENT_TOO_LARGE', 422)
    suffix = PurePath(name.lower()).suffix
    if suffix in BINARY or data.startswith((b'%PDF-', b'\x89PNG', b'PK\x03\x04')) and suffix not in OFFICE:
        raise BoundaryError('ATTACHMENT_UNSUPPORTED', 422)
    extracted = office_text(suffix, data) if suffix in OFFICE else visible_text(data)
    text = extracted[:MAX_TEXT]
    if offset > len(text):
        raise BoundaryError('ATTACHMENT_INVALID_OFFSET', 422)
    end = min(offset + CHUNK, len(text))
    return {'content': text[offset:end], 'offset': offset, 'next_offset': end if end < len(text) else None,
            'content_truncated': len(extracted) > MAX_TEXT}
