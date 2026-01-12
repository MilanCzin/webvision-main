"""
Backend module for Python code analysis.
Provides AST analysis, keyword extraction, PyFlakes diagnostics, and AI-powered explanations.
"""

from pyflakes.api import check
from pyflakes.reporter import Reporter
from io import StringIO, BytesIO
import google.generativeai as genai
from dotenv import load_dotenv
import os
import ast
import asttokens
import keyword
import tokenize
import re

# Load environment variables
load_dotenv()


class MetadataVisitor(ast.NodeVisitor):
    """AST visitor that collects metadata about variables, functions, classes, and imports."""
    
    def __init__(self, asttokens_ref):
        self.atok = asttokens_ref
        self.variables = []
        self.functions = []
        self.classes = []
        self.imports = []

    def _pos(self, node):
        """Extract position information from an AST node."""
        start, end = self.atok.get_text_range(node)
        return {"start": start, "end": end, "line": node.lineno, "col": node.col_offset}

    def visit_Name(self, node):
        kind = "load" if isinstance(node.ctx, ast.Load) else "assign"
        pos = self._pos(node)
        self.variables.append({"name": node.id, "kind": kind, **pos})
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        pos = self._pos(node)
        self.functions.append({"name": node.name, **pos})
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        pos = self._pos(node)
        self.classes.append({"name": node.name, **pos})
        self.generic_visit(node)
    
    def visit_import(self, node):
        for alias in node.names:
            pos = self._pos(node)
            self.imports.append({"name": alias.asname or alias.name, **pos})

    def visit_importFrom(self, node):
        for alias in node.names:
            pos = self._pos(node)
            self.imports.append({"name": alias.asname or alias.name, **pos})


def extract_keywords_positions(code: str):
    """
    Extract all Python keywords from code with their positions.
    
    Args:
        code: Python source code as a string
        
    Returns:
        List of dicts containing keyword name, start, end, line, and col
    """
    keywords_positions = []
    tokens = tokenize.tokenize(BytesIO(code.encode('utf-8')).readline)
    for tok in tokens:
        tok_type = tok.type
        tok_string = tok.string
        if tok_type == tokenize.NAME and keyword.iskeyword(tok_string):
            keywords_positions.append({
                "name": tok_string,
                "start": tok.start[1] + sum(len(l) + 1 for l in code.splitlines()[:tok.start[0]-1]),
                "end": None,
                "line": tok.start[0],
                "col": tok.start[1]
            })
            keywords_positions[-1]["end"] = keywords_positions[-1]["start"] + len(tok_string)
    return keywords_positions


def parse_pyflakes(output: str, code: str):
    """
    Parse PyFlakes output into structured diagnostics.
    
    Args:
        output: Raw PyFlakes output string
        code: Original source code
        
    Returns:
        List of diagnostic dictionaries with message, line, col, start, and end
    """
    diagnostics = []
    for line in output.splitlines():
        if ":" not in line:
            continue
        parts = line.split(":")
        if len(parts) < 3:
            continue
        _, line_no, message = parts[0], parts[1], ":".join(parts[2:])
        line_no = int(line_no.strip())
        msg = message.strip()

        var_name = None
        if "undefined name" in msg:
            m = re.search(r"'([^']+)'", msg)
            if m:
                var_name = m.group(1)

        col = None
        start = None
        end = None
        if var_name:
            lines = code.splitlines()
            if 1 <= line_no <= len(lines):
                line_text = lines[line_no - 1]
                col = line_text.find(var_name)
                if col != -1:
                    char_count_before = sum(len(l) + 1 for l in lines[:line_no - 1])
                    start = char_count_before + col
                    end = start + len(var_name)

        diagnostics.append({
            "message": msg,
            "line": line_no,
            "col": col,
            "start": start,
            "end": end
        })
    return diagnostics


def analyze(code: str):
    """
    Perform comprehensive static analysis on Python code.
    
    Args:
        code: Python source code as a string
        
    Returns:
        Dictionary containing:
            - symbols: variables, functions, classes, imports, keywords
            - pyflakes_raw: raw PyFlakes output
            - pyflakes: structured PyFlakes diagnostics
    """
    # 1) AST metadata
    atok = asttokens.ASTTokens(code, parse=True)
    visitor = MetadataVisitor(atok)
    visitor.visit(atok.tree)
    
    # 2) Keywords metadata
    keywords_positions = extract_keywords_positions(code)
    
    # 3) PyFlakes diagnostics
    stdout = StringIO()
    stderr = StringIO()
    reporter = Reporter(stdout, stderr)
    check(code, filename="<input>", reporter=reporter)
    pyflakes_raw = stdout.getvalue().strip()
    pyflakes_structured = parse_pyflakes(pyflakes_raw, code)
    
    return {
        "symbols": {            
            "variables": visitor.variables,
            "functions": visitor.functions,
            "classes": visitor.classes,
            "imports": visitor.imports,
            "keywords": keywords_positions
        },
        "pyflakes_raw": pyflakes_raw,
        "pyflakes": pyflakes_structured
    }


def gemini_explain(code: str, static_info: str, model: str = "gemini-2.5-flash") -> tuple:
    """
    Generate AI-powered explanation of Python code using Google Gemini.
    
    Args:
        code: Python source code as a string
        static_info: JSON string of static analysis results
        model: Gemini model name to use
        
    Returns:
        Tuple of (prompt, explanation_text)
    """
    prompt = f"""
    You are a Python code analysis assistant.
    Static analysis information:
    {static_info}
    Explain clearly what the following Python code does.
    Focus on high-level behavior and key operations.
    {code}
    """
    
    # Configure Gemini API
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return prompt, "Error: GEMINI_API_KEY not found in .env file"
    
    genai.configure(api_key=api_key)
    model_instance = genai.GenerativeModel(model)
    response = model_instance.generate_content(prompt)
    return prompt, response.text
