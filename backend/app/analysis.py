"""仅解析源代码，不导入、不执行学生代码。保留源位置供人工复核。"""
import hashlib
import importlib
from pathlib import PurePosixPath
from collections import defaultdict
from tree_sitter import Language, Parser

EXTENSIONS = {".py": "python", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp", ".hxx": "cpp",
              ".java": "java", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript", ".tsx": "typescript"}
IGNORED = {"node_modules", ".git", "vendor", "dist", "build", "target", ".venv", "venv", "__pycache__", "coverage"}
PARSERS = {}


def language_for(path):
    return EXTENSIONS.get(PurePosixPath(path).suffix.lower())


def ignored(path):
    return bool(set(PurePosixPath(path).parts) & IGNORED) or path.endswith((".min.js", ".generated.ts"))


def parser_for(language, path=""):
    key = "tsx" if path.lower().endswith(".tsx") else language
    if key not in PARSERS:
        module = importlib.import_module("tree_sitter_" + ("typescript" if key == "tsx" else language))
        function = "language_tsx" if key == "tsx" else "language_typescript" if language == "typescript" else "language"
        PARSERS[key] = Parser(Language(getattr(module, function)()))
    return PARSERS[key]


def tokenize(path, source):
    lang = language_for(path)
    if not lang:
        return [], []
    raw = source.encode("utf-8")
    root = parser_for(lang, path).parse(raw).root_node
    if path.lower().endswith(".h") and root.has_error:
        alternative = parser_for("cpp", path).parse(raw).root_node
        if not alternative.has_error:
            root = alternative  # .h 同时用于 C 和 C++，不能把 C++ 声明误报为 C 语法错误。
    tokens, issues = [], []
    stack = [root]
    seen_errors = set()
    while stack:
        node = stack.pop()
        if node.type == "ERROR" or node.is_missing:
            line = node.start_point.row + 1
            if line not in seen_errors:
                issues.append({"path": path, "line": line, "category": "syntax", "message": "解析器发现语法疑点，请复核；这不是运行测试结果。"})
                seen_errors.add(line)
        if "comment" in node.type:
            continue
        if node.child_count:
            stack.extend(reversed(node.children))
        elif node.end_byte > node.start_byte:
            text = raw[node.start_byte:node.end_byte].decode("utf-8", errors="replace")
            if "identifier" in node.type or node.type in {"type_identifier", "property_identifier"}:
                text = "IDENT"
            elif "string" in node.type or "char" in node.type:
                text = "STR"
            elif any(k in node.type for k in ("integer", "float", "number", "decimal")):
                text = "NUM"
            tokens.append((text, node.start_point.row + 1))
    return tokens, issues


def static_review(files):
    issues, languages = [], set()
    for path, source in files.items():
        languages.add(language_for(path))
        _, syntax = tokenize(path, source)
        issues.extend(syntax)
        for line, text in enumerate(source.splitlines(), 1):
            if text.rstrip() != text:
                issues.append({"path": path, "line": line, "category": "style", "message": "行尾存在空白，可清理以方便协作；不扣分。"})
            if len(text) > 120:
                issues.append({"path": path, "line": line, "category": "style", "message": "长行可适当拆分，改善可读性；不扣分。"})
        if len(source.splitlines()) > 12 and not any(x in source for x in ("#", "//", "/*", '"""', "'''")):
            issues.append({"path": path, "line": 1, "category": "comments", "message": "可为关键思路补充解释性注释；不扣分。"})
    return {"files": len(files), "languages": sorted(x for x in languages if x), "issues": issues[:300],
            "executed": False, "note": "静态解析与建议，不代表代码已运行或结果已验证。"}


def fingerprints(tokens, k=8, window=5):
    if len(tokens) < k:
        return {}
    hashes = [int.from_bytes(hashlib.blake2b("\x1f".join(t[0] for t in tokens[i:i+k]).encode(), digest_size=8).digest(), "big") for i in range(len(tokens)-k+1)]
    result = defaultdict(list)
    selected = set()
    w = min(window, len(hashes))
    for start in range(len(hashes)-w+1):
        # 最小值并列时取最右侧位置，符合 Winnowing 定义。
        index = min(range(start, start+w), key=lambda i: (hashes[i], -i))
        if index not in selected:
            result[hashes[index]].append((tokens[index][1], tokens[index+k-1][1]))
            selected.add(index)
    return dict(result)


def source_fingerprints(files, excluded=None):
    result = defaultdict(lambda: defaultdict(list))
    for path, source in files.items():
        if ignored(path) or not language_for(path):
            continue
        tokens, _ = tokenize(path, source)
        for value, locations in fingerprints(tokens).items():
            language = language_for(path)
            if excluded and value in excluded.get(language, {}):
                continue
            result[language][value].extend({"path": path, "start": a, "end": b} for a, b in locations)
    return {lang: dict(values) for lang, values in result.items()}


def compare_sources(left, right, excluded=None):
    a, b = source_fingerprints(left, excluded), source_fingerprints(right, excluded)
    pairs, scores = [], []
    for language in a.keys() & b.keys():
        common = a[language].keys() & b[language].keys()
        denominator = min(len(a[language]), len(b[language]))
        score = len(common) / denominator if denominator else 0
        scores.append(score)
        for value in sorted(common)[:30]:
            left_location, right_location = a[language][value][0], b[language][value][0]
            def evidence(location, files):
                lines = files[location["path"]].splitlines()
                # 位置完整保留，长片段只显示前 12 行，以免报告无限膨胀。
                end = min(location["end"], location["start"] + 11)
                return {**location, "snippet": "\n".join(lines[location["start"] - 1:end])[:3000]}
            pairs.append({"language": language, "left": evidence(left_location, left), "right": evidence(right_location, right)})
    return {"similarity": round(max(scores, default=0), 4), "matches": pairs,
            "insufficient": not any(a.values()) or not any(b.values())}

