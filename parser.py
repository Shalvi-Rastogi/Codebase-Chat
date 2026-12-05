import ast
import os
from tree_sitter_language_pack import (
    DownloadError,
    LanguageNotFoundError,
    ParseFailedError,
    ParseTimeoutError,
    ParserSetupError,
    ProcessConfig,
    detect_language_from_path,
    process,
)

IGNORED_DIRECTORIES = {
    ".git",
    ".next",
    ".venv",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "venv",
}
MAX_SOURCE_BYTES = 1_000_000

def parse_file(filepath):
    extension = os.path.splitext(filepath)[1].lower()
    language = detect_language_from_path(filepath)
    if extension != ".py" and language is not None:
        return parse_tree_sitter_file(filepath, language)
    if extension != ".py":
        return []

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        source = f.read()

    source_lines = source.splitlines()
    tree = ast.parse(source)
    chunks = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            class_name = node.name
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    chunks.append(make_chunk(child, source_lines, filepath, class_name))

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not isinstance(getattr(node, "parent_class", None), ast.ClassDef):
                pass

    top_level_functions = [
        n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    for node in top_level_functions:
        chunks.append(make_chunk(node, source_lines, filepath, class_name=None))

    return chunks


def parse_tree_sitter_file(filepath, language):
    if os.path.getsize(filepath) > MAX_SOURCE_BYTES:
        print(f"Skipping {filepath} (file exceeds {MAX_SOURCE_BYTES} bytes)")
        return []

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        source = f.read()

    result = process(
        source,
        ProcessConfig(
            language=language,
            structure=True,
            imports=False,
            exports=False,
            parse_timeout_ms=5_000,
            max_source_bytes=MAX_SOURCE_BYTES,
        ),
    )
    source_lines = source.splitlines()
    chunks = []
    _collect_tree_sitter_chunks(result.structure, source_lines, filepath, chunks)
    return chunks


def _collect_tree_sitter_chunks(items, source_lines, filepath, chunks, class_name=None):
    class_kinds = {"class", "enum", "impl", "interface", "struct", "trait"}
    function_kinds = {"constructor", "function", "method"}

    for item in items:
        kind = str(getattr(item.kind, "value", item.kind)).lower().split(".")[-1]
        item_class_name = item.name if kind in class_kinds else class_name

        if kind in function_kinds and item.span is not None:
            start_index = item.span.start_line
            end_index = item.span.end_line
            start_line = start_index + 1
            end_line = end_index + 1
            chunks.append(
                {
                    "file": filepath,
                    "class": class_name,
                    "function": item.name or f"anonymous_function_{start_line}",
                    "start_line": start_line,
                    "end_line": end_line,
                    "code": "\n".join(source_lines[start_index:end_index + 1]),
                }
            )

        _collect_tree_sitter_chunks(
            item.children,
            source_lines,
            filepath,
            chunks,
            item_class_name,
        )


def make_chunk(node, source_lines, filepath, class_name):
    start = node.lineno
    end = node.end_lineno
    code_text = "\n".join(source_lines[start - 1:end])

    return {
        "file": filepath,
        "class": class_name,
        "function": node.name,
        "start_line": start,
        "end_line": end,
        "code": code_text,
    }


# if __name__ == "__main__":
#     result = parse_file("sample.py")
#     for chunk in result:
#         label = f"{chunk['class']}.{chunk['function']}" if chunk['class'] else chunk['function']
#         print(f"--- {label} (lines {chunk['start_line']}-{chunk['end_line']}) ---")
#         print(chunk['code'])
#         print()


if __name__ == "__main__":
    result = parse_file("sample.py")
    for chunk in result:
        label = f"{chunk['class']}.{chunk['function']}" if chunk['class'] else chunk['function']
        print(f"--- {label} (lines {chunk['start_line']}-{chunk['end_line']}) ---")

        
def parse_repo(folder_path):
    all_chunks = []

    for root, dirs, files in os.walk(folder_path):
        dirs[:] = [directory for directory in dirs if directory not in IGNORED_DIRECTORIES]
        for file in files:
            filepath = os.path.join(root, file)
            extension = os.path.splitext(file)[1].lower()
            if extension != ".py" and detect_language_from_path(filepath) is None:
                continue
            try:
                chunks = parse_file(filepath)
                all_chunks.extend(chunks)
            except SyntaxError:
                print(f"Skipping {filepath} (syntax error)")
            except (
                DownloadError,
                LanguageNotFoundError,
                ParseFailedError,
                ParseTimeoutError,
                ParserSetupError,
            ) as error:
                print(f"Skipping {filepath} ({type(error).__name__}: {error})")

    return all_chunks