import pytest
from app.analysis import static_review, compare_sources, source_fingerprints, tokenize


@pytest.mark.parametrize('path,code', [('a.py','def f(x):\n    return x+1\n'), ('a.c','int f(int x) { return x+1; }'), ('a.cpp','int f(int x) { return x+1; }'), ('A.java','class A { int f(int x) { return x+1; } }'), ('a.js','function f(x) { return x+1; }'), ('a.ts','function f(x: number): number { return x+1; }'), ('a.tsx','const App = () => <div>Hello</div>;')])
def test_supported_languages_parse_without_execution(path, code):
    result = static_review({path: code})
    assert result['executed'] is False
    assert not [x for x in result['issues'] if x['category'] == 'syntax']


@pytest.mark.parametrize('path,code', [('a.py','def f(:\n return 3'), ('a.c','int f( { return 2; }'), ('A.java','class A { void x( { }'), ('a.js','function { return ;')])
def test_syntax_issues_include_source_location(path, code):
    issues = static_review({path: code})['issues']
    assert any(x['category'] == 'syntax' and x['path'] == path and x['line'] >= 1 for x in issues)


def test_rename_comments_and_partial_copy():
    original = 'def total(items):\n    result = 0\n    for item in items:\n        result += item\n    return result\n'
    renamed = '# Different comment\ndef compute(values):\n    answer = 0\n    for element in values:\n        answer += element\n    return answer\n'
    result = compare_sources({'a.py': original}, {'b.py': renamed})
    assert result['similarity'] == 1
    match = result['matches'][0]
    assert match['left']['snippet'] == '\n'.join(original.splitlines()[match['left']['start']-1:match['left']['end']])
    assert match['right']['snippet'] == '\n'.join(renamed.splitlines()[match['right']['start']-1:match['right']['end']])
    expanded = renamed + '\ndef unrelated():\n    return {"other": 42}\n'
    assert compare_sources({'a.py': original}, {'b.py': expanded})['similarity'] > .8


def test_templates_short_code_and_generated_files():
    source = 'def total(items):\n    value = 0\n    for item in items:\n        value += item\n    return value\n'
    baseline = source_fingerprints({'template.py': source})
    assert compare_sources({'a.py': source}, {'b.py': source}, baseline)['similarity'] == 0
    assert compare_sources({'a.py': 'x=1'}, {'b.py': 'y=1'})['insufficient']
    assert not source_fingerprints({'node_modules/a.js': 'function f(x) { return x*x + x; }'})
    assert not compare_sources({'a.py': source}, {'a.js': 'function f(x) { return x; }'})['matches']


def test_cpp_header_with_h_extension_uses_compatible_parser():
    result = static_review({'api.h': 'class Example { public: int value() { return 1; } };'})
    assert not [issue for issue in result['issues'] if issue['category'] == 'syntax']
