"use strict";

/*
 * 珞珈开源聊天界面的 Markdown 渲染与代码高亮。
 *
 * 无依赖、无构建步骤：以普通脚本加载后暴露 window.LuoJiaMarkdown：
 *   render(text)           -> DocumentFragment
 *   renderInto(node, text) -> 清空 node 并追加 render(text)
 *   highlight(code, lang)  -> DocumentFragment（span.tok-xxx 词法单元）
 *
 * 所有节点均由 document.createElement / textContent 构造，绝不通过
 * HTML 字符串注入或文档写入 API 生成内容。
 */

(function (global) {
  const maximumHighlightLength = 200 * 1024;
  const maximumBlockDepth = 24;
  const maximumInlineDepth = 8;
  const maximumJsxDepth = 6;
  const copyResetDelay = 1200;

  const jsKeywords = new Set([
    "as", "async", "await", "break", "case", "catch", "class", "const", "continue",
    "debugger", "default", "delete", "do", "else", "export", "extends", "finally",
    "for", "from", "function", "get", "if", "import", "in", "instanceof", "let",
    "new", "of", "return", "set", "static", "super", "switch", "this", "throw",
    "try", "typeof", "var", "void", "while", "with", "yield",
  ]);
  const tsKeywords = new Set(jsKeywords);
  ["abstract", "asserts", "declare", "enum", "implements", "infer", "interface", "is",
    "keyof", "namespace", "override", "private", "protected", "public", "readonly",
    "satisfies", "type", "unique", "using"].forEach((word) => tsKeywords.add(word));

  const jsTypes = new Set([
    "true", "false", "null", "undefined", "NaN", "Infinity",
    "any", "bigint", "boolean", "never", "number", "object", "string", "symbol", "unknown",
  ]);

  const goKeywords = new Set([
    "break", "case", "chan", "const", "continue", "default", "defer", "else",
    "fallthrough", "for", "func", "go", "goto", "if", "import", "interface", "map",
    "package", "range", "return", "select", "struct", "switch", "type", "var",
  ]);
  const goTypes = new Set([
    "bool", "byte", "complex64", "complex128", "error", "float32", "float64", "int",
    "int8", "int16", "int32", "int64", "rune", "string", "uint", "uint8", "uint16",
    "uint32", "uint64", "uintptr", "nil", "true", "false", "iota", "any", "comparable",
  ]);

  const rustKeywords = new Set([
    "as", "async", "await", "break", "const", "continue", "crate", "dyn", "else",
    "enum", "extern", "false", "fn", "for", "if", "impl", "in", "let", "loop",
    "match", "mod", "move", "mut", "pub", "ref", "return", "self", "Self", "static",
    "struct", "super", "trait", "true", "type", "unsafe", "use", "where", "while", "yield",
  ]);
  const rustTypes = new Set([
    "bool", "char", "str", "i8", "i16", "i32", "i64", "i128", "isize",
    "u8", "u16", "u32", "u64", "u128", "usize", "f32", "f64",
    "String", "Vec", "Option", "Result", "Box", "None", "Some", "Ok", "Err",
  ]);

  const javaKeywords = new Set([
    "abstract", "assert", "boolean", "break", "byte", "case", "catch", "char",
    "class", "const", "continue", "default", "do", "double", "else", "enum",
    "extends", "final", "finally", "float", "for", "goto", "if", "implements",
    "import", "instanceof", "int", "interface", "long", "native", "new", "package",
    "private", "protected", "public", "record", "return", "sealed", "short", "static",
    "strictfp", "super", "switch", "synchronized", "this", "throw", "throws",
    "transient", "try", "var", "volatile", "while", "yield", "permits",
  ]);
  const javaTypes = new Set([
    "true", "false", "null", "String", "Object", "Integer", "Long", "Double",
    "Float", "Boolean", "Character", "Byte", "Short", "List", "Map", "Set",
  ]);

  const pythonKeywords = new Set([
    "and", "as", "assert", "async", "await", "break", "class", "continue", "def",
    "del", "elif", "else", "except", "finally", "for", "from", "global", "if",
    "import", "in", "is", "lambda", "nonlocal", "not", "or", "pass", "raise",
    "return", "try", "while", "with", "yield",
  ]);
  const pythonTypes = new Set([
    "True", "False", "None", "int", "str", "float", "bool", "list", "dict", "set",
    "tuple", "bytes", "object", "Exception",
  ]);

  const shellKeywords = new Set([
    "if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done",
    "case", "esac", "in", "function", "select", "time", "coproc", "return", "exit",
    "local", "export", "readonly", "declare", "typeset", "unset", "shift", "source",
    "alias", "unalias", "eval", "exec", "trap", "set", "ulimit", "umask", "wait",
    "let", "break", "continue", "true", "false",
  ]);
  const shellSubcommands = new Set([
    "if", "then", "else", "elif", "for", "while", "until", "do", "in", "case",
  ]);

  const sqlKeywords = new Set([
    "add", "all", "alter", "and", "any", "as", "asc", "begin", "between", "by",
    "cascade", "case", "check", "column", "commit", "constraint", "create", "cross",
    "current_date", "current_time", "current_timestamp", "database", "default",
    "delete", "desc", "distinct", "drop", "else", "end", "except", "exists",
    "foreign", "from", "full", "grant", "group", "having", "in", "index", "inner",
    "insert", "intersect", "into", "is", "join", "key", "left", "like", "limit",
    "natural", "not", "offset", "on", "or", "order", "outer", "primary", "references",
    "revoke", "right", "rollback", "select", "set", "table", "then", "transaction",
    "trigger", "union", "unique", "update", "using", "values", "view", "when", "where", "with",
  ]);
  const sqlTypes = new Set([
    "bigint", "boolean", "bytea", "char", "date", "decimal", "double", "float", "int",
    "integer", "json", "jsonb", "numeric", "real", "serial", "bigserial", "smallint",
    "text", "time", "timestamp", "timestamptz", "uuid", "varchar",
    "true", "false", "null",
  ]);

  const pythonTypesForClass = pythonTypes;
  const functionIntroducers = new Set([
    "function", "def", "class", "struct", "enum", "trait", "impl", "interface",
    "type", "fn", "func", "new", "namespace", "module",
  ]);

  const languageAliases = {
    ts: "ts",
    typescript: "ts",
    js: "js",
    javascript: "js",
    mjs: "js",
    cjs: "js",
    jsx: "jsx",
    tsx: "tsx",
    json: "json",
    py: "py",
    python: "py",
    sh: "sh",
    bash: "sh",
    shell: "sh",
    zsh: "sh",
    sql: "sql",
    go: "go",
    rs: "rs",
    rust: "rs",
    java: "java",
    css: "css",
    html: "html",
    xml: "html",
    yaml: "yaml",
    yml: "yaml",
    md: "md",
    markdown: "md",
    diff: "diff",
    patch: "diff",
  };

  const numberPattern = /[+-]?(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?)/y;
  const hexColorPattern = /#[0-9a-fA-F]{3,8}(?![0-9a-fA-F])/y;
  const inlineSpecialPattern = /(?:[`*_~!]|\[|\n|https?:\/\/)/gi;
  const linkPattern = /\[([^\]\n]{0,1000})\]\(([^()\s<>]{1,2000})\)/y;
  const strongPattern = /\*\*(?=\S)([^\n]*?\S)\*\*/y;
  const italicStarPattern = /\*(?=\S)([^*\n]*?\S)\*/y;
  const italicUnderPattern = /(?<![\w])_(?=\S)([^_\n]*?\S)_(?![\w])/y;
  const strikePattern = /~~(?=\S)([^~\n]*?\S)~~/y;
  const bareUrlPattern = /https?:\/\/[^\s<>"'`]+/iy;
  const taskPattern = /^\[([ xX])\](?:[ \t]+([\s\S]*)|$)/;
  const fencePattern = /^ {0,3}(`{3,}|~{3,})[ \t]*([^\n`]*)$/;
  const headingPattern = /^ {0,3}(#{1,6})(?:[ \t]+([\s\S]*?))?[ \t]*$/;
  const rulePattern = /^ {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$/;
  const quotePattern = /^ {0,3}>[ \t]?([\s\S]*)$/;
  const listPattern = /^([ \t]*)([-*+]|\d{1,9}[.)])([ \t]+|$)([\s\S]*)$/;
  const separatorCellPattern = /^:?-+:?$/;
  const closingFencePattern = /^ {0,3}(`{3,}|~{3,})[ \t]*$/;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function text(value) {
    return document.createTextNode(value);
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function isBlankLine(line) {
    return /^[ \t]*$/.test(line);
  }

  function isDigit(char) {
    return typeof char === "string" && char >= "0" && char <= "9";
  }

  function isSpaceChar(char) {
    return char === " " || char === "\t" || char === "\n" || char === "\r" || char === "\f" || char === "\v";
  }

  function isWordStart(char) {
    return typeof char === "string" && /[A-Za-z_$]/.test(char);
  }

  function isWordPart(char) {
    return typeof char === "string" && /[A-Za-z0-9_$]/.test(char);
  }

  function isOperatorChar(char) {
    return typeof char === "string" && "{}()[];,.:=+-*/%<>!&|^~?@#`".indexOf(char) >= 0;
  }

  function indentWidth(prefix) {
    let width = 0;
    for (let index = 0; index < prefix.length; index++) {
      if (prefix[index] === " ") {
        width += 1;
      } else if (prefix[index] === "\t") {
        width += 4 - (width % 4);
      } else {
        break;
      }
    }
    return width;
  }

  function stripIndent(line, columns) {
    let width = 0;
    let index = 0;
    while (index < line.length && width < columns) {
      const char = line[index];
      if (char === " ") {
        width += 1;
        index += 1;
      } else if (char === "\t") {
        width += 4 - (width % 4);
        index += 1;
      } else {
        break;
      }
    }
    return line.slice(index);
  }

  /* ---------------------------------------------------------------- 行内解析 */

  function safeUrl(raw) {
    const value = String(raw).trim();
    if (!/^https?:\/\//i.test(value)) return null;
    if (/[\s\u0000-\u001f\u007f]/.test(value)) return null;
    let parsed = null;
    try {
      parsed = new URL(value);
    } catch (error) {
      return null;
    }
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
    if (parsed.username || parsed.password) return null;
    if (!parsed.hostname) return null;
    return parsed.href;
  }

  function nextSpecialIndex(source, from) {
    inlineSpecialPattern.lastIndex = from;
    const match = inlineSpecialPattern.exec(source);
    return match ? match.index : source.length;
  }

  function matchCodeSpan(source, index) {
    if (source[index] !== "`") return null;
    let length = 0;
    while (source[index + length] === "`") length += 1;
    const ticks = "`".repeat(length);
    const close = source.indexOf(ticks, index + length);
    if (close < 0) return null;
    let value = source.slice(index + length, close);
    if (value.length > 1 && value.startsWith(" ") && value.endsWith(" ") && value.trim() !== "") {
      value = value.slice(1, -1);
    }
    return { value: value, end: close + length };
  }

  function matchLink(source, index) {
    if (source[index] !== "[") return null;
    linkPattern.lastIndex = index;
    const match = linkPattern.exec(source);
    if (!match) return null;
    const href = safeUrl(match[2]);
    if (!href) return null;
    return { href: href, label: match[1], end: index + match[0].length };
  }

  function trimTrailingUrlPunctuation(value) {
    let result = value;
    while (result.length > 0 && ".,;:!?*_~'\"".indexOf(result[result.length - 1]) >= 0) {
      result = result.slice(0, -1);
    }
    let open = 0;
    let close = 0;
    for (let index = 0; index < result.length; index++) {
      if (result[index] === "(") open += 1;
      else if (result[index] === ")") close += 1;
    }
    while (result.endsWith(")") && close > open) {
      result = result.slice(0, -1);
      close -= 1;
    }
    return result;
  }

  function matchBareUrl(source, index) {
    if (source[index] !== "h" && source[index] !== "H") return null;
    bareUrlPattern.lastIndex = index;
    const match = bareUrlPattern.exec(source);
    if (!match) return null;
    const label = trimTrailingUrlPunctuation(match[0]);
    if (!label) return null;
    const href = safeUrl(label);
    if (!href) return null;
    return { href: href, label: label, end: index + label.length };
  }

  function wrapInline(tag, className, content, depth) {
    const node = element(tag, className);
    node.appendChild(inlineFragment(content, depth + 1, true));
    return node;
  }

  function matchEmphasis(source, index, depth) {
    const char = source[index];
    if (char === "*") {
      if (source.startsWith("**", index)) {
        strongPattern.lastIndex = index;
        const strong = strongPattern.exec(source);
        if (strong && strong[1].trim() !== "") {
          return { node: wrapInline("strong", "bold", strong[1], depth), end: index + strong[0].length };
        }
      }
      italicStarPattern.lastIndex = index;
      const italic = italicStarPattern.exec(source);
      if (italic && italic[1].trim() !== "") {
        return { node: wrapInline("em", "italic", italic[1], depth), end: index + italic[0].length };
      }
      return null;
    }
    if (char === "_") {
      italicUnderPattern.lastIndex = index;
      const italic = italicUnderPattern.exec(source);
      if (italic && italic[1].trim() !== "") {
        return { node: wrapInline("em", "italic", italic[1], depth), end: index + italic[0].length };
      }
      return null;
    }
    if (char === "~" && source.startsWith("~~", index)) {
      strikePattern.lastIndex = index;
      const strike = strikePattern.exec(source);
      if (strike && strike[1].trim() !== "") {
        return { node: wrapInline("del", "strike", strike[1], depth), end: index + strike[0].length };
      }
      return null;
    }
    return null;
  }

  function buildAnchor(href, label, depth) {
    const anchor = element("a", "link");
    anchor.setAttribute("href", href);
    anchor.setAttribute("target", "_blank");
    anchor.setAttribute("rel", "noopener noreferrer");
    anchor.appendChild(inlineFragment(label, depth + 1, false));
    return anchor;
  }

  function inlineFragment(value, depth, allowLinks) {
    const fragment = document.createDocumentFragment();
    const nesting = typeof depth === "number" ? depth : 0;
    const linksAllowed = allowLinks !== false;
    const source = value === null || value === undefined ? "" : String(value);
    if (nesting > maximumInlineDepth) {
      fragment.appendChild(text(source));
      return fragment;
    }
    let index = 0;
    while (index < source.length) {
      const special = nextSpecialIndex(source, index);
      if (special > index) {
        fragment.appendChild(text(source.slice(index, special)));
        index = special;
        continue;
      }
      const char = source[index];
      if (char === "`") {
        const span = matchCodeSpan(source, index);
        if (span) {
          fragment.appendChild(element("code", "inline-code", span.value));
          index = span.end;
          continue;
        }
        fragment.appendChild(text(char));
        index += 1;
        continue;
      }
      if (char === "\n") {
        fragment.appendChild(element("br"));
        index += 1;
        continue;
      }
      if (linksAllowed && char === "[") {
        const link = matchLink(source, index);
        if (link) {
          fragment.appendChild(buildAnchor(link.href, link.label, nesting));
          index = link.end;
          continue;
        }
      }
      if (linksAllowed && char === "!" && source[index + 1] === "[") {
        const link = matchLink(source, index + 1);
        if (link) {
          fragment.appendChild(text(source.slice(index, link.end)));
          index = link.end;
          continue;
        }
      }
      if (char === "*" || char === "_" || char === "~") {
        const emphasis = matchEmphasis(source, index, nesting);
        if (emphasis) {
          fragment.appendChild(emphasis.node);
          index = emphasis.end;
          continue;
        }
        fragment.appendChild(text(char));
        index += 1;
        continue;
      }
      const bare = matchBareUrl(source, index);
      if (bare) {
        fragment.appendChild(buildAnchor(bare.href, bare.label, nesting));
        index = bare.end;
        continue;
      }
      fragment.appendChild(text(char));
      index += 1;
    }
    return fragment;
  }

  function paragraphNode(content) {
    const node = element("p", "paragraph");
    node.appendChild(inlineFragment(content, 0, true));
    return node;
  }

  /* ---------------------------------------------------------------- 块级解析 */

  function matchFence(line) {
    const match = fencePattern.exec(line);
    if (!match) return null;
    return {
      char: match[1][0],
      length: match[1].length,
      info: match[2].trim(),
    };
  }

  function isClosingFence(line, fence) {
    const match = closingFencePattern.exec(line);
    return Boolean(match) && match[1][0] === fence.char && match[1].length >= fence.length;
  }

  function matchHeading(line) {
    const match = headingPattern.exec(line);
    if (!match) return null;
    let content = match[2] === undefined ? "" : match[2];
    content = content.replace(/[ \t]+#+[ \t]*$/, "").trim();
    return { level: match[1].length, content: content };
  }

  function matchRule(line) {
    return rulePattern.test(line);
  }

  function matchQuote(line) {
    const match = quotePattern.exec(line);
    return match ? match[1] : null;
  }

  function matchListItem(line) {
    const match = listPattern.exec(line);
    if (!match) return null;
    const indent = indentWidth(match[1]);
    const ordered = /^\d/.test(match[2]);
    const gapWidth = match[3] ? indentWidth(match[3]) : 0;
    const gap = gapWidth >= 1 && gapWidth <= 4 ? gapWidth : 1;
    return {
      ordered: ordered,
      number: ordered ? parseInt(match[2], 10) : 1,
      indent: indent,
      contentIndent: indent + match[2].length + gap,
      content: match[4],
    };
  }

  function matchTask(content) {
    const match = taskPattern.exec(content);
    if (!match) return null;
    return {
      checked: match[1].toLowerCase() === "x",
      content: match[2] === undefined ? "" : match[2],
    };
  }

  function startsBlock(line) {
    return Boolean(matchFence(line)) ||
      Boolean(matchHeading(line)) ||
      matchRule(line) ||
      matchQuote(line) !== null ||
      Boolean(matchListItem(line));
  }

  function languageToken(info) {
    const first = info.split(/[ \t]+/)[0] || "";
    return first.replace(/[^A-Za-z0-9_+#.-]/g, "").toLowerCase();
  }

  function parseFence(lines, start, fence) {
    const body = [];
    let index = start + 1;
    while (index < lines.length) {
      if (isClosingFence(lines[index], fence)) {
        index += 1;
        break;
      }
      body.push(lines[index]);
      index += 1;
    }
    return {
      node: buildCodeBlock(languageToken(fence.info), body.join("\n")),
      next: index,
    };
  }

  function splitTableRow(line) {
    const cells = [];
    let current = "";
    for (let index = 0; index < line.length; index++) {
      const char = line[index];
      if (char === "\\" && line[index + 1] === "|") {
        current += "|";
        index += 1;
        continue;
      }
      if (char === "|") {
        cells.push(current);
        current = "";
        continue;
      }
      current += char;
    }
    cells.push(current);
    const trimmed = line.trim();
    if (trimmed.startsWith("|")) cells.shift();
    if (trimmed.endsWith("|") && cells.length > 0) cells.pop();
    return cells.map((cell) => cell.trim());
  }

  function isTableSeparator(line) {
    if (line.indexOf("|") < 0) return false;
    const cells = splitTableRow(line);
    return cells.length > 0 && cells.every((cell) => separatorCellPattern.test(cell));
  }

  function alignmentOf(cell) {
    const left = cell.startsWith(":");
    const right = cell.endsWith(":");
    if (left && right) return "center";
    if (right) return "right";
    if (left) return "left";
    return "";
  }

  function applyAlignment(cell, alignment) {
    if (alignment) cell.className = "align-" + alignment;
  }

  function tryTable(lines, start) {
    const headerLine = lines[start];
    const separatorLine = lines[start + 1];
    if (!headerLine || headerLine.indexOf("|") < 0) return null;
    if (!separatorLine || !isTableSeparator(separatorLine)) return null;
    const headerCells = splitTableRow(headerLine);
    const separatorCells = splitTableRow(separatorLine);
    if (headerCells.length === 0 || headerCells.length !== separatorCells.length) return null;
    const alignments = separatorCells.map(alignmentOf);
    const rows = [];
    let index = start + 2;
    while (index < lines.length) {
      const line = lines[index];
      if (isBlankLine(line)) break;
      if (line.indexOf("|") < 0) break;
      if (startsBlock(line)) break;
      rows.push(splitTableRow(line));
      index += 1;
    }
    const wrap = element("div", "table-wrap");
    const table = element("table");
    const head = element("thead");
    const headRow = element("tr");
    headerCells.forEach((cell, column) => {
      const cellNode = element("th");
      cellNode.setAttribute("scope", "col");
      applyAlignment(cellNode, alignments[column]);
      cellNode.appendChild(inlineFragment(cell, 0, true));
      headRow.appendChild(cellNode);
    });
    head.appendChild(headRow);
    table.appendChild(head);
    if (rows.length > 0) {
      const body = element("tbody");
      rows.forEach((row) => {
        const rowNode = element("tr");
        for (let column = 0; column < headerCells.length; column++) {
          const cellNode = element("td");
          applyAlignment(cellNode, alignments[column]);
          cellNode.appendChild(inlineFragment(row[column] === undefined ? "" : row[column], 0, true));
          rowNode.appendChild(cellNode);
        }
        body.appendChild(rowNode);
      });
      table.appendChild(body);
    }
    wrap.appendChild(table);
    return { node: wrap, next: index };
  }

  function headingNode(level, content) {
    const node = element("h" + level, "heading");
    node.appendChild(inlineFragment(content, 0, true));
    return node;
  }

  function finishListItem(item, depth) {
    const node = element("li", "list-item");
    if (item.task) {
      node.classList.add("task");
      if (item.checked) node.classList.add("checked");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.disabled = true;
      checkbox.className = "task-checkbox";
      checkbox.checked = item.checked;
      if (item.checked) checkbox.setAttribute("checked", "");
      node.appendChild(checkbox);
      node.appendChild(document.createTextNode(" "));
    }
    const contentLines = item.lines.slice();
    while (contentLines.length > 0 && isBlankLine(contentLines[contentLines.length - 1])) contentLines.pop();
    let children = [];
    if (contentLines.length > 0) {
      children = depth >= maximumBlockDepth
        ? [paragraphNode(contentLines.join("\n"))]
        : parseBlocks(contentLines, depth + 1);
    }
    const first = children[0];
    if (first && first.tagName === "P") {
      while (first.firstChild) node.appendChild(first.firstChild);
      children = children.slice(1);
    }
    children.forEach((child) => node.appendChild(child));
    return node;
  }

  function parseList(lines, start, depth) {
    const first = matchListItem(lines[start]);
    const baseIndent = first.indent;
    const ordered = first.ordered;
    const node = element(ordered ? "ol" : "ul", "list");
    if (ordered) node.setAttribute("start", String(first.number));
    let index = start;
    let current = null;
    const flush = function () {
      if (current) {
        node.appendChild(finishListItem(current, depth));
        current = null;
      }
    };
    while (index < lines.length) {
      const line = lines[index];
      if (isBlankLine(line)) {
        let look = index + 1;
        while (look < lines.length && isBlankLine(lines[look])) look += 1;
        if (look >= lines.length) {
          index = look;
          break;
        }
        const nextMarker = matchListItem(lines[look]);
        const nextIndent = indentWidth(lines[look]);
        if (nextIndent > baseIndent) {
          if (current) current.lines.push("");
          index = look;
          continue;
        }
        if (nextMarker && nextMarker.indent === baseIndent && nextMarker.ordered === ordered) {
          index = look;
          continue;
        }
        break;
      }
      const marker = matchListItem(line);
      const indent = indentWidth(line);
      if (indent === baseIndent && marker) {
        if (marker.ordered !== ordered) break;
        flush();
        current = { indented: marker.contentIndent, lines: [marker.content], task: false, checked: false };
        const task = matchTask(marker.content);
        if (task) {
          current.task = true;
          current.checked = task.checked;
          current.lines = [task.content];
        }
        index += 1;
        continue;
      }
      if (indent <= baseIndent) {
        if (current && indent === baseIndent && !startsBlock(line)) {
          current.lines.push(line.trim());
          index += 1;
          continue;
        }
        break;
      }
      if (!current) break;
      current.lines.push(stripIndent(line, current.indented));
      index += 1;
    }
    flush();
    return { node: node, next: index };
  }

  function parseBlockquote(lines, start, depth) {
    const inner = [];
    let index = start;
    while (index < lines.length) {
      const line = lines[index];
      if (isBlankLine(line)) {
        let look = index + 1;
        while (look < lines.length && isBlankLine(lines[look])) look += 1;
        if (look < lines.length && matchQuote(lines[look]) !== null) {
          inner.push("");
          index = look;
          continue;
        }
        break;
      }
      const quoted = matchQuote(line);
      if (quoted !== null) {
        inner.push(quoted);
        index += 1;
        continue;
      }
      if (inner.length > 0 && !isBlankLine(inner[inner.length - 1]) && !startsBlock(line)) {
        inner.push(line.trim());
        index += 1;
        continue;
      }
      break;
    }
    const node = element("blockquote", "blockquote");
    if (depth >= maximumBlockDepth) {
      if (inner.length > 0) node.appendChild(paragraphNode(inner.join("\n")));
      return { node: node, next: index };
    }
    parseBlocks(inner, depth + 1).forEach((child) => node.appendChild(child));
    return { node: node, next: index };
  }

  function parseParagraph(lines, start) {
    const content = [];
    let index = start;
    while (index < lines.length) {
      const line = lines[index];
      if (isBlankLine(line)) break;
      if (content.length > 0 && startsBlock(line)) break;
      content.push(line.trim());
      index += 1;
    }
    return { node: paragraphNode(content.join("\n")), next: index };
  }

  function parseBlocks(lines, depth) {
    const nodes = [];
    let index = 0;
    while (index < lines.length) {
      const line = lines[index];
      if (isBlankLine(line)) {
        index += 1;
        continue;
      }
      const fence = matchFence(line);
      if (fence) {
        const block = parseFence(lines, index, fence);
        nodes.push(block.node);
        index = block.next;
        continue;
      }
      const heading = matchHeading(line);
      if (heading) {
        nodes.push(headingNode(heading.level, heading.content));
        index += 1;
        continue;
      }
      if (matchRule(line)) {
        nodes.push(element("hr"));
        index += 1;
        continue;
      }
      if (matchQuote(line) !== null) {
        const quote = parseBlockquote(lines, index, depth);
        nodes.push(quote.node);
        index = quote.next;
        continue;
      }
      const table = tryTable(lines, index);
      if (table) {
        nodes.push(table.node);
        index = table.next;
        continue;
      }
      if (matchListItem(line)) {
        const list = parseList(lines, index, depth);
        nodes.push(list.node);
        index = list.next;
        continue;
      }
      const paragraph = parseParagraph(lines, index);
      nodes.push(paragraph.node);
      index = paragraph.next;
    }
    return nodes;
  }

  /* -------------------------------------------------------------- 代码块与复制 */

  function appendCopyFeedback(buttonNode) {
    let timer = 0;
    return function (label) {
      buttonNode.textContent = label;
      if (timer) clearTimeout(timer);
      timer = setTimeout(function () {
        timer = 0;
        buttonNode.textContent = "复制";
      }, copyResetDelay);
    };
  }

  function buildCodeBlock(language, codeText) {
    const block = element("div", "code-block");
    const head = element("div", "code-head");
    head.appendChild(element("span", "code-lang", language));
    const copy = element("button", "code-copy", "复制");
    copy.type = "button";
    copy.setAttribute("aria-label", "复制代码");
    const feedback = appendCopyFeedback(copy);
    copy.addEventListener("click", function () {
      const clipboard = global.navigator ? global.navigator.clipboard : null;
      if (!clipboard || typeof clipboard.writeText !== "function") {
        feedback("复制失败");
        return;
      }
      let result = null;
      try {
        result = clipboard.writeText(codeText);
      } catch (error) {
        feedback("复制失败");
        return;
      }
      if (result && typeof result.then === "function") {
        result.then(function () {
          feedback("已复制");
        }, function () {
          feedback("复制失败");
        });
      } else {
        feedback("复制失败");
      }
    });
    head.appendChild(copy);
    block.appendChild(head);
    const pre = element("pre");
    const code = element("code", language ? "language-" + language : "");
    code.appendChild(highlight(codeText, language));
    pre.appendChild(code);
    block.appendChild(pre);
    return block;
  }

  /* ---------------------------------------------------------------- 词法高亮 */

  function pushToken(tokens, className, value) {
    if (!value) return;
    const last = tokens.length > 0 ? tokens[tokens.length - 1] : null;
    if (last && last.className === className && (className === "" || className === "tok-op")) {
      last.value += value;
      return;
    }
    tokens.push({ className: className, value: value });
  }

  function lineEnd(code, start) {
    const index = code.indexOf("\n", start);
    return index < 0 ? code.length : index;
  }

  function blockCommentEnd(code, start) {
    const index = code.indexOf("*/", start + 2);
    return index < 0 ? code.length : index + 2;
  }

  function stringEnd(code, start, quote) {
    let index = start + 1;
    while (index < code.length) {
      const char = code[index];
      if (char === "\\") {
        index += 2;
        continue;
      }
      if (char === quote) return index + 1;
      if (char === "\n" && quote !== "`") return index + 1;
      index += 1;
    }
    return code.length;
  }

  function sqlStringEnd(code, start, quote) {
    let index = start + 1;
    while (index < code.length) {
      const char = code[index];
      if (char === quote) {
        if (code[index + 1] === quote) {
          index += 2;
          continue;
        }
        return index + 1;
      }
      if (char === "\n") return index + 1;
      index += 1;
    }
    return code.length;
  }

  function nextNonSpace(code, start) {
    let index = start;
    while (index < code.length && isSpaceChar(code[index])) index += 1;
    return index;
  }

  function keywordsFor(language) {
    if (language === "ts" || language === "tsx") return tsKeywords;
    if (language === "js" || language === "jsx") return jsKeywords;
    if (language === "java") return javaKeywords;
    if (language === "go") return goKeywords;
    return rustKeywords;
  }

  function typesFor(language) {
    if (language === "ts" || language === "tsx" || language === "js" || language === "jsx") return jsTypes;
    if (language === "java") return javaTypes;
    if (language === "go") return goTypes;
    return rustTypes;
  }

  function isJsxTagStart(code, index) {
    const next = code[index + 1];
    if (next === "/") return isWordStart(code[index + 2]);
    return isWordStart(next);
  }

  function findMatchingBrace(code, start) {
    let depth = 0;
    let index = start;
    while (index < code.length) {
      const char = code[index];
      if (char === "\"" || char === "'" || char === "`") {
        index = stringEnd(code, index, char);
        continue;
      }
      if (char === "/" && code[index + 1] === "/") {
        index = lineEnd(code, index);
        continue;
      }
      if (char === "/" && code[index + 1] === "*") {
        index = blockCommentEnd(code, index);
        continue;
      }
      if (char === "{") depth += 1;
      else if (char === "}") {
        depth -= 1;
        if (depth === 0) return index + 1;
      }
      index += 1;
    }
    return code.length;
  }

  function scanJsxTag(code, index, tokens, depth) {
    let cursor = index + 1;
    let prefix = "<";
    if (code[cursor] === "/") {
      prefix = "</";
      cursor += 1;
    }
    const nameStart = cursor;
    while (cursor < code.length && (isWordPart(code[cursor]) || code[cursor] === "." || code[cursor] === ":" || code[cursor] === "-")) cursor += 1;
    if (cursor === nameStart) return index;
    pushToken(tokens, "tok-op", prefix);
    pushToken(tokens, "tok-tag", code.slice(nameStart, cursor));
    while (cursor < code.length) {
      const char = code[cursor];
      if (isSpaceChar(char)) {
        let end = cursor + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(cursor, end));
        cursor = end;
        continue;
      }
      if (char === "/" && code[cursor + 1] === ">") {
        pushToken(tokens, "tok-op", "/>");
        return cursor + 2;
      }
      if (char === ">") {
        pushToken(tokens, "tok-op", ">");
        return cursor + 1;
      }
      if (char === "=") {
        pushToken(tokens, "tok-op", "=");
        cursor += 1;
        continue;
      }
      if (char === "\"" || char === "'") {
        const end = stringEnd(code, cursor, char);
        pushToken(tokens, "tok-str", code.slice(cursor, end));
        cursor = end;
        continue;
      }
      if (char === "{") {
        const end = findMatchingBrace(code, cursor);
        const closed = end <= code.length && code[end - 1] === "}";
        const inner = closed ? code.slice(cursor + 1, end - 1) : code.slice(cursor + 1);
        pushToken(tokens, "tok-op", "{");
        if (depth < maximumJsxDepth) {
          tokenizeCLike(inner, "ts", depth + 1).forEach((token) => pushToken(tokens, token.className, token.value));
        } else {
          pushToken(tokens, "", inner);
        }
        if (closed) pushToken(tokens, "tok-op", "}");
        cursor = end;
        continue;
      }
      if (char === "<") return cursor;
      if (isWordStart(char)) {
        const start = cursor;
        cursor += 1;
        while (cursor < code.length && isWordPart(code[cursor])) cursor += 1;
        pushToken(tokens, "tok-attr", code.slice(start, cursor));
        continue;
      }
      pushToken(tokens, "tok-op", char);
      cursor += 1;
    }
    return cursor;
  }

  function tokenizeCLike(code, language, depth) {
    const tokens = [];
    const keywords = keywordsFor(language);
    const types = typesFor(language);
    const allowsTemplate = language === "js" || language === "ts" || language === "jsx" || language === "tsx";
    const allowsJsx = language === "jsx" || language === "tsx";
    let index = 0;
    let lastWord = "";
    while (index < code.length) {
      const char = code[index];
      if (isSpaceChar(char)) {
        let end = index + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "/" && code[index + 1] === "/") {
        const end = lineEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "/" && code[index + 1] === "*") {
        const end = blockCommentEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "\"" || char === "'" || (char === "`" && allowsTemplate)) {
        const end = stringEnd(code, index, char);
        pushToken(tokens, "tok-str", code.slice(index, end));
        lastWord = "";
        index = end;
        continue;
      }
      if (char === "<" && allowsJsx && depth < maximumJsxDepth && isJsxTagStart(code, index)) {
        const end = scanJsxTag(code, index, tokens, depth);
        if (end > index) {
          lastWord = "";
          index = end;
          continue;
        }
      }
      if (isDigit(char) || (char === "." && isDigit(code[index + 1])) || (char === "-" && isDigit(code[index + 1]))) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(code);
        if (number) {
          pushToken(tokens, "tok-num", number[0]);
          lastWord = "";
          index += number[0].length;
          continue;
        }
      }
      if (isWordStart(char)) {
        const start = index;
        index += 1;
        while (index < code.length && isWordPart(code[index])) index += 1;
        const word = code.slice(start, index);
        const after = nextNonSpace(code, index);
        let className = "";
        if (types.has(word)) className = "tok-typ";
        else if (keywords.has(word)) className = "tok-kw";
        else if (functionIntroducers.has(lastWord) || (after < code.length && code[after] === "(")) className = "tok-fn";
        pushToken(tokens, className, word);
        lastWord = word;
        continue;
      }
      if (isOperatorChar(char)) {
        pushToken(tokens, "tok-op", char);
        lastWord = "";
        index += 1;
        continue;
      }
      pushToken(tokens, "", char);
      index += 1;
    }
    return tokens;
  }

  function tokenizePython(code) {
    const tokens = [];
    let index = 0;
    let lastWord = "";
    while (index < code.length) {
      const char = code[index];
      if (isSpaceChar(char)) {
        let end = index + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "#") {
        const end = lineEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "\"" || char === "'") {
        const triple = code.startsWith(char + char + char, index);
        let end = index;
        if (triple) {
          const close = code.indexOf(char + char + char, index + 3);
          end = close < 0 ? code.length : close + 3;
        } else {
          end = stringEnd(code, index, char);
        }
        pushToken(tokens, "tok-str", code.slice(index, end));
        lastWord = "";
        index = end;
        continue;
      }
      if (isDigit(char) || (char === "." && isDigit(code[index + 1]))) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(code);
        if (number) {
          pushToken(tokens, "tok-num", number[0]);
          lastWord = "";
          index += number[0].length;
          continue;
        }
      }
      if (isWordStart(char)) {
        const start = index;
        index += 1;
        while (index < code.length && isWordPart(code[index])) index += 1;
        const word = code.slice(start, index);
        const after = nextNonSpace(code, index);
        let className = "";
        if (pythonTypesForClass.has(word)) className = "tok-typ";
        else if (pythonKeywords.has(word)) className = "tok-kw";
        else if (lastWord === "def" || lastWord === "class" || (after < code.length && code[after] === "(")) className = "tok-fn";
        pushToken(tokens, className, word);
        lastWord = word;
        continue;
      }
      if (isOperatorChar(char)) {
        pushToken(tokens, "tok-op", char);
        lastWord = "";
        index += 1;
        continue;
      }
      pushToken(tokens, "", char);
      index += 1;
    }
    return tokens;
  }

  function shellStringEnd(code, start, quote) {
    let index = start + 1;
    while (index < code.length) {
      const char = code[index];
      if (quote === "\"" && char === "\\") {
        index += 2;
        continue;
      }
      if (char === quote) return index + 1;
      index += 1;
    }
    return code.length;
  }

  function shellVariableEnd(code, start) {
    if (code[start + 1] === "{") {
      const close = code.indexOf("}", start + 2);
      return close < 0 ? code.length : close + 1;
    }
    if (code[start + 1] === "(") {
      const close = code.indexOf(")", start + 2);
      return close < 0 ? code.length : close + 1;
    }
    let index = start + 1;
    while (index < code.length && /[A-Za-z0-9_?$!#@*]/.test(code[index])) index += 1;
    return index;
  }

  function startsShellComment(code, index) {
    if (index === 0) return true;
    const previous = code[index - 1];
    return isSpaceChar(previous) || previous === ";" || previous === "|" || previous === "&" || previous === "(";
  }

  function tokenizeShell(code) {
    const tokens = [];
    let index = 0;
    let commandExpected = true;
    while (index < code.length) {
      const char = code[index];
      if (char === "\n") {
        pushToken(tokens, "", "\n");
        index += 1;
        commandExpected = true;
        continue;
      }
      if (isSpaceChar(char)) {
        let end = index + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "#" && startsShellComment(code, index)) {
        const end = lineEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "'" || char === "\"") {
        const end = shellStringEnd(code, index, char);
        pushToken(tokens, "tok-str", code.slice(index, end));
        index = end;
        commandExpected = false;
        continue;
      }
      if (char === "`") {
        const close = code.indexOf("`", index + 1);
        const end = close < 0 ? code.length : close + 1;
        pushToken(tokens, "tok-str", code.slice(index, end));
        index = end;
        commandExpected = false;
        continue;
      }
      if (char === "$") {
        const end = shellVariableEnd(code, index);
        pushToken(tokens, "tok-typ", code.slice(index, end));
        index = end;
        commandExpected = false;
        continue;
      }
      if (char === "-" && /[A-Za-z-]/.test(code[index + 1] || "")) {
        let end = index + 1;
        while (end < code.length && /[A-Za-z0-9-]/.test(code[end])) end += 1;
        pushToken(tokens, "tok-attr", code.slice(index, end));
        index = end;
        continue;
      }
      if (isDigit(char)) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(code);
        if (number) {
          pushToken(tokens, "tok-num", number[0]);
          index += number[0].length;
          commandExpected = false;
          continue;
        }
      }
      if (isWordStart(char)) {
        const start = index;
        index += 1;
        while (index < code.length && /[A-Za-z0-9_.-]/.test(code[index])) index += 1;
        const word = code.slice(start, index);
        let className = "";
        if (shellKeywords.has(word)) className = "tok-kw";
        else if (commandExpected) className = "tok-fn";
        pushToken(tokens, className, word);
        commandExpected = shellKeywords.has(word) && shellSubcommands.has(word);
        continue;
      }
      if (isOperatorChar(char)) {
        pushToken(tokens, "tok-op", char);
        index += 1;
        if (char === "|" || char === "&" || char === ";" || char === "(" || char === "{") commandExpected = true;
        continue;
      }
      pushToken(tokens, "", char);
      index += 1;
    }
    return tokens;
  }

  function tokenizeSql(code) {
    const tokens = [];
    let index = 0;
    let lastWord = "";
    while (index < code.length) {
      const char = code[index];
      if (isSpaceChar(char)) {
        let end = index + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "-" && code[index + 1] === "-") {
        const end = lineEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "/" && code[index + 1] === "*") {
        const end = blockCommentEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "'" || char === "\"" || char === "`") {
        const end = sqlStringEnd(code, index, char);
        pushToken(tokens, "tok-str", code.slice(index, end));
        lastWord = "";
        index = end;
        continue;
      }
      if (isDigit(char) || (char === "." && isDigit(code[index + 1]))) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(code);
        if (number) {
          pushToken(tokens, "tok-num", number[0]);
          lastWord = "";
          index += number[0].length;
          continue;
        }
      }
      if (isWordStart(char)) {
        const start = index;
        index += 1;
        while (index < code.length && isWordPart(code[index])) index += 1;
        const word = code.slice(start, index);
        const lower = word.toLowerCase();
        const after = nextNonSpace(code, index);
        let className = "";
        if (sqlTypes.has(lower)) className = "tok-typ";
        else if (sqlKeywords.has(lower)) className = "tok-kw";
        else if (lastWord === "table" || lastWord === "into" || lastWord === "update" ||
          (after < code.length && code[after] === "(")) className = "tok-fn";
        pushToken(tokens, className, word);
        lastWord = lower;
        continue;
      }
      if (isOperatorChar(char)) {
        pushToken(tokens, "tok-op", char);
        lastWord = "";
        index += 1;
        continue;
      }
      pushToken(tokens, "", char);
      index += 1;
    }
    return tokens;
  }

  function tokenizeJson(code) {
    const tokens = [];
    let index = 0;
    while (index < code.length) {
      const char = code[index];
      if (isSpaceChar(char)) {
        let end = index + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "\"") {
        const end = stringEnd(code, index, char);
        let look = end;
        while (look < code.length && isSpaceChar(code[look])) look += 1;
        pushToken(tokens, code[look] === ":" ? "tok-prop" : "tok-str", code.slice(index, end));
        index = end;
        continue;
      }
      if (isDigit(char) || (char === "-" && isDigit(code[index + 1]))) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(code);
        if (number) {
          pushToken(tokens, "tok-num", number[0]);
          index += number[0].length;
          continue;
        }
      }
      if (isWordStart(char)) {
        const start = index;
        index += 1;
        while (index < code.length && isWordPart(code[index])) index += 1;
        const word = code.slice(start, index);
        if (word === "true" || word === "false" || word === "null") pushToken(tokens, "tok-typ", word);
        else pushToken(tokens, "", word);
        continue;
      }
      pushToken(tokens, "tok-op", char);
      index += 1;
    }
    return tokens;
  }

  function tokenizeHtml(code) {
    const tokens = [];
    let index = 0;
    while (index < code.length) {
      const char = code[index];
      if (char !== "<") {
        let end = index + 1;
        while (end < code.length && code[end] !== "<") end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (code.startsWith("<!--", index)) {
        const close = code.indexOf("-->", index + 4);
        const end = close < 0 ? code.length : close + 3;
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (code.startsWith("<![CDATA[", index)) {
        const close = code.indexOf("]]>", index + 9);
        const end = close < 0 ? code.length : close + 3;
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (code.startsWith("<!", index) || code.startsWith("<?", index)) {
        const close = code.indexOf(">", index + 2);
        const end = close < 0 ? code.length : close + 1;
        pushToken(tokens, "tok-kw", code.slice(index, end));
        index = end;
        continue;
      }
      let cursor = index + 1;
      let prefix = "<";
      if (code[cursor] === "/") {
        prefix = "</";
        cursor += 1;
      }
      if (!isWordStart(code[cursor])) {
        pushToken(tokens, "", "<");
        index += 1;
        continue;
      }
      const nameStart = cursor;
      while (cursor < code.length && (isWordPart(code[cursor]) || code[cursor] === ":" || code[cursor] === "-")) cursor += 1;
      pushToken(tokens, "tok-op", prefix);
      pushToken(tokens, "tok-tag", code.slice(nameStart, cursor));
      while (cursor < code.length) {
        const inner = code[cursor];
        if (isSpaceChar(inner)) {
          let end = cursor + 1;
          while (end < code.length && isSpaceChar(code[end])) end += 1;
          pushToken(tokens, "", code.slice(cursor, end));
          cursor = end;
          continue;
        }
        if (inner === ">") {
          pushToken(tokens, "tok-op", ">");
          cursor += 1;
          break;
        }
        if (inner === "/" && code[cursor + 1] === ">") {
          pushToken(tokens, "tok-op", "/>");
          cursor += 2;
          break;
        }
        if (inner === "=") {
          pushToken(tokens, "tok-op", "=");
          cursor += 1;
          continue;
        }
        if (inner === "\"" || inner === "'") {
          const end = stringEnd(code, cursor, inner);
          pushToken(tokens, "tok-str", code.slice(cursor, end));
          cursor = end;
          continue;
        }
        if (inner === "<") break;
        if (isWordStart(inner) || inner === "@" || inner === ":") {
          const start = cursor;
          cursor += 1;
          while (cursor < code.length && (isWordPart(code[cursor]) || code[cursor] === ":" || code[cursor] === "." || code[cursor] === "-" || code[cursor] === "@")) cursor += 1;
          pushToken(tokens, "tok-attr", code.slice(start, cursor));
          continue;
        }
        pushToken(tokens, "tok-op", inner);
        cursor += 1;
      }
      index = cursor;
    }
    return tokens;
  }

  function tokenizeCss(code) {
    const tokens = [];
    let index = 0;
    let depth = 0;
    while (index < code.length) {
      const char = code[index];
      if (isSpaceChar(char)) {
        let end = index + 1;
        while (end < code.length && isSpaceChar(code[end])) end += 1;
        pushToken(tokens, "", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "/" && code[index + 1] === "*") {
        const end = blockCommentEnd(code, index);
        pushToken(tokens, "tok-com", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "\"" || char === "'") {
        const end = stringEnd(code, index, char);
        pushToken(tokens, "tok-str", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "{") {
        pushToken(tokens, "tok-op", "{");
        depth += 1;
        index += 1;
        continue;
      }
      if (char === "}") {
        pushToken(tokens, "tok-op", "}");
        depth = Math.max(0, depth - 1);
        index += 1;
        continue;
      }
      if (char === "@") {
        let end = index + 1;
        while (end < code.length && isWordPart(code[end])) end += 1;
        pushToken(tokens, "tok-kw", code.slice(index, end));
        index = end;
        continue;
      }
      if (char === "#") {
        hexColorPattern.lastIndex = index;
        const color = hexColorPattern.exec(code);
        if (color) {
          pushToken(tokens, "tok-num", color[0]);
          index += color[0].length;
          continue;
        }
        pushToken(tokens, "tok-op", "#");
        index += 1;
        continue;
      }
      if (char === "-" && code[index + 1] === "-") {
        let end = index + 2;
        while (end < code.length && (isWordPart(code[end]) || code[end] === "-")) end += 1;
        const name = code.slice(index, end);
        let look = end;
        while (look < code.length && (code[look] === " " || code[look] === "\t")) look += 1;
        pushToken(tokens, depth > 0 && code[look] === ":" ? "tok-prop" : "tok-attr", name);
        index = end;
        continue;
      }
      if (isDigit(char) || (char === "." && isDigit(code[index + 1])) || (char === "-" && isDigit(code[index + 1]))) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(code);
        if (number) {
          let end = index + number[0].length;
          while (end < code.length && /[A-Za-z%]/.test(code[end])) end += 1;
          pushToken(tokens, "tok-num", code.slice(index, end));
          index = end;
          continue;
        }
      }
      if (isWordStart(char)) {
        let end = index + 1;
        while (end < code.length && (isWordPart(code[end]) || code[end] === "-")) end += 1;
        const word = code.slice(index, end);
        let look = end;
        while (look < code.length && (code[look] === " " || code[look] === "\t")) look += 1;
        let className = "";
        if (look < code.length && code[look] === ":") className = depth > 0 ? "tok-prop" : "tok-tag";
        else if (look < code.length && code[look] === "(") className = "tok-fn";
        else if (depth === 0) className = "tok-tag";
        pushToken(tokens, className, word);
        index = end;
        continue;
      }
      pushToken(tokens, "tok-op", char);
      index += 1;
    }
    return tokens;
  }

  function yamlKeyEnd(line, start) {
    let index = start;
    if (line[index] === "\"" || line[index] === "'") {
      const quote = line[index];
      const close = line.indexOf(quote, index + 1);
      if (close < 0) return -1;
      let after = close + 1;
      while (after < line.length && (line[after] === " " || line[after] === "\t")) after += 1;
      return line[after] === ":" ? after : -1;
    }
    while (index < line.length) {
      const char = line[index];
      if (char === "#" && (index === start || /[ \t]/.test(line[index - 1]))) return -1;
      if (char === ":" && (index + 1 >= line.length || line[index + 1] === " " || line[index + 1] === "\t")) {
        return index;
      }
      index += 1;
    }
    return -1;
  }

  function yamlScalar(line, start, tokens) {
    let index = start;
    while (index < line.length) {
      const char = line[index];
      if (char === " " || char === "\t") {
        let end = index + 1;
        while (end < line.length && (line[end] === " " || line[end] === "\t")) end += 1;
        pushToken(tokens, "", line.slice(index, end));
        index = end;
        continue;
      }
      if (char === "#" && (index === start || /[ \t]/.test(line[index - 1]))) {
        pushToken(tokens, "tok-com", line.slice(index));
        return;
      }
      if (char === "\"" || char === "'") {
        const close = line.indexOf(char, index + 1);
        const end = close < 0 ? line.length : close + 1;
        pushToken(tokens, "tok-str", line.slice(index, end));
        index = end;
        continue;
      }
      if (char === "[" || char === "]" || char === "{" || char === "}" || char === ",") {
        pushToken(tokens, "tok-op", char);
        index += 1;
        continue;
      }
      if (char === "|" || char === ">") {
        pushToken(tokens, "tok-kw", char);
        index += 1;
        continue;
      }
      if (char === "&" || char === "*" || char === "!") {
        const startMark = index;
        index += 1;
        while (index < line.length && /[A-Za-z0-9_.-]/.test(line[index])) index += 1;
        pushToken(tokens, "tok-attr", line.slice(startMark, index));
        continue;
      }
      if (isDigit(char) || (char === "-" && isDigit(line[index + 1]))) {
        numberPattern.lastIndex = index;
        const number = numberPattern.exec(line);
        if (number) {
          pushToken(tokens, "tok-num", number[0]);
          index += number[0].length;
          continue;
        }
      }
      if (isWordStart(char)) {
        const start = index;
        index += 1;
        while (index < line.length && /[A-Za-z0-9_-]/.test(line[index])) index += 1;
        const word = line.slice(start, index);
        if (/^(true|false|null|yes|no|on|off|~)$/i.test(word)) pushToken(tokens, "tok-typ", word);
        else pushToken(tokens, "", word);
        continue;
      }
      pushToken(tokens, "tok-op", char);
      index += 1;
    }
  }

  function tokenizeYamlLine(line, tokens) {
    let index = 0;
    while (index < line.length && (line[index] === " " || line[index] === "\t")) index += 1;
    if (index > 0) pushToken(tokens, "", line.slice(0, index));
    if (index >= line.length) return;
    const rest = line.slice(index);
    if (/^(-{3}|\.{3})([ \t]|$)/.test(rest)) {
      pushToken(tokens, "tok-kw", rest);
      return;
    }
    if (/^-[ \t]+/.test(rest)) {
      pushToken(tokens, "tok-op", "-");
      index += 1;
      while (index < line.length && (line[index] === " " || line[index] === "\t")) index += 1;
    }
    const keyEnd = yamlKeyEnd(line, index);
    if (keyEnd >= 0) {
      pushToken(tokens, "tok-prop", line.slice(index, keyEnd));
      pushToken(tokens, "tok-op", ":");
      index = keyEnd + 1;
    }
    yamlScalar(line, index, tokens);
  }

  function tokenizeYaml(code) {
    const tokens = [];
    const lines = code.split("\n");
    for (let index = 0; index < lines.length; index++) {
      if (index > 0) pushToken(tokens, "", "\n");
      tokenizeYamlLine(lines[index], tokens);
    }
    return tokens;
  }

  function tokenizeMarkdownInline(line, start, tokens) {
    let index = start;
    while (index < line.length) {
      const char = line[index];
      if (char === "`") {
        let run = 0;
        while (line[index + run] === "`") run += 1;
        const ticks = "`".repeat(run);
        const close = line.indexOf(ticks, index + run);
        if (close >= 0) {
          pushToken(tokens, "tok-str", line.slice(index, close + run));
          index = close + run;
          continue;
        }
        pushToken(tokens, "", char);
        index += 1;
        continue;
      }
      if (char === "*" || char === "_" || char === "~") {
        let end = index;
        while (end < line.length && line[end] === char) end += 1;
        pushToken(tokens, "tok-op", line.slice(index, end));
        index = end;
        continue;
      }
      if (char === "[" && line.indexOf("](", index + 1) >= 0) {
        const close = line.indexOf("](", index + 1);
        const urlEnd = line.indexOf(")", close + 2);
        if (urlEnd >= 0) {
          pushToken(tokens, "", line.slice(index, close + 2));
          pushToken(tokens, "tok-attr", line.slice(close + 2, urlEnd));
          pushToken(tokens, "tok-op", ")");
          index = urlEnd + 1;
          continue;
        }
      }
      let end = index + 1;
      while (end < line.length && "`*_~[".indexOf(line[end]) < 0) end += 1;
      pushToken(tokens, "", line.slice(index, end));
      index = end;
    }
  }

  function tokenizeMarkdownLine(line, tokens) {
    const heading = /^ {0,3}(#{1,6})([ \t][\s\S]*)?$/.exec(line);
    if (heading) {
      pushToken(tokens, "tok-kw", heading[1]);
      if (heading[2]) pushToken(tokens, "", heading[2]);
      return;
    }
    if (/^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$/.test(line)) {
      pushToken(tokens, "tok-kw", line);
      return;
    }
    let index = 0;
    const indent = /^[ \t]*/.exec(line)[0];
    if (indent) {
      pushToken(tokens, "", indent);
      index = indent.length;
    }
    const quote = /^>[ \t]?/.exec(line.slice(index));
    if (quote) {
      pushToken(tokens, "tok-op", quote[0]);
      index += quote[0].length;
    }
    const list = /^(?:[-*+]|\d{1,9}[.)])(?:[ \t]+|$)/.exec(line.slice(index));
    if (list) {
      pushToken(tokens, "tok-op", list[0]);
      index += list[0].length;
    }
    tokenizeMarkdownInline(line, index, tokens);
  }

  function tokenizeMarkdown(code) {
    const tokens = [];
    const lines = code.split("\n");
    let fence = null;
    for (let index = 0; index < lines.length; index++) {
      const line = lines[index];
      if (index > 0) pushToken(tokens, "", "\n");
      const fenceMatch = /^[ \t]*(`{3,}|~{3,})/.exec(line);
      if (fence) {
        if (fenceMatch && fenceMatch[1][0] === fence.char && fenceMatch[1].length >= fence.length) {
          pushToken(tokens, "tok-kw", line);
          fence = null;
        } else {
          pushToken(tokens, "", line);
        }
        continue;
      }
      if (fenceMatch) {
        pushToken(tokens, "tok-kw", line);
        fence = { char: fenceMatch[1][0], length: fenceMatch[1].length };
        continue;
      }
      tokenizeMarkdownLine(line, tokens);
    }
    return tokens;
  }

  function tokenizeDiff(code) {
    const tokens = [];
    const lines = code.split("\n");
    for (let index = 0; index < lines.length; index++) {
      const line = lines[index];
      const suffix = index < lines.length - 1 ? "\n" : "";
      let className = "";
      if (/^(diff |index |new file|deleted file|similarity index|rename )/.test(line)) className = "tok-com";
      else if (/^(\+\+\+|---)(\s|$)/.test(line)) className = "tok-kw";
      else if (line.startsWith("@@")) className = "tok-kw";
      else if (line.startsWith("+")) className = "tok-ins";
      else if (line.startsWith("-")) className = "tok-del";
      pushToken(tokens, className, line + suffix);
    }
    return tokens;
  }

  function tokenize(code, language) {
    if (language === "js" || language === "ts" || language === "java" || language === "go" || language === "rs" ||
      language === "jsx" || language === "tsx") {
      return tokenizeCLike(code, language, 0);
    }
    if (language === "py") return tokenizePython(code);
    if (language === "sh") return tokenizeShell(code);
    if (language === "sql") return tokenizeSql(code);
    if (language === "json") return tokenizeJson(code);
    if (language === "html") return tokenizeHtml(code);
    if (language === "css") return tokenizeCss(code);
    if (language === "yaml") return tokenizeYaml(code);
    if (language === "md") return tokenizeMarkdown(code);
    if (language === "diff") return tokenizeDiff(code);
    return [{ className: "", value: code }];
  }

  function normalizeLanguage(language) {
    const value = language === null || language === undefined ? "" : String(language);
    const cleaned = value.trim().toLowerCase().replace(/^language-/, "").replace(/[^a-z0-9+#.-]/g, "");
    if (!cleaned) return "";
    return languageAliases[cleaned] || "";
  }

  function tokenElement(token) {
    if (!token.className) return document.createTextNode(token.value);
    return element("span", token.className, token.value);
  }

  /* ---------------------------------------------------------------- 对外接口 */

  function highlight(value, language) {
    const source = value === null || value === undefined ? "" : String(value);
    const fragment = document.createDocumentFragment();
    if (!source) return fragment;
    const normalized = normalizeLanguage(language);
    if (!normalized) {
      fragment.appendChild(document.createTextNode(source));
      return fragment;
    }
    const head = source.slice(0, maximumHighlightLength);
    const tail = source.slice(maximumHighlightLength);
    try {
      tokenize(head, normalized).forEach((token) => fragment.appendChild(tokenElement(token)));
    } catch (error) {
      clearNode(fragment);
      fragment.appendChild(document.createTextNode(head));
    }
    if (tail) fragment.appendChild(document.createTextNode(tail));
    return fragment;
  }

  function render(value) {
    const source = value === null || value === undefined ? "" : String(value);
    const fragment = document.createDocumentFragment();
    if (!source) return fragment;
    try {
      const lines = source.replace(/\r\n?/g, "\n").split("\n");
      parseBlocks(lines, 0).forEach((node) => fragment.appendChild(node));
    } catch (error) {
      clearNode(fragment);
      fragment.appendChild(element("p", "paragraph", source));
    }
    return fragment;
  }

  function renderInto(node, value) {
    if (!node) return;
    clearNode(node);
    node.appendChild(render(value));
  }

  global.LuoJiaMarkdown = Object.freeze({
    render: render,
    renderInto: renderInto,
    highlight: highlight,
  });
})(typeof window === "undefined" ? globalThis : window);
