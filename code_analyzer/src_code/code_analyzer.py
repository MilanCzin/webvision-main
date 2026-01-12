### Install
# pip install --upgrade streamlit
# pip install --upgrade pyflakes
# pip install --upgrade asttokens
# pip install --upgrade google-generativeai
# pip install --upgrade python-dotenv
# pip install --upgrade streamlit-code-editor

# Get your Gemini API key from: https://aistudio.google.com/app/apikey
# Create a .env file in the same directory with:
# GEMINI_API_KEY=your_api_key_here

# run code with command: streamlit run code_analyzer.py

from pyflakes.api import check
from pyflakes.reporter import Reporter
from io import StringIO
from io import BytesIO
import google.generativeai as genai
from dotenv import load_dotenv
import os

import streamlit as st
from code_editor import code_editor
import ast
import asttokens
import json
import keyword
import tokenize
import re

# Load environment variables
load_dotenv()




# -------------------------------# AST Metadata Collector# -------------------------------
class MetadataVisitor(ast.NodeVisitor):
    def __init__(self, asttokens_ref):
        self.atok = asttokens_ref
        self.variables = []
        self.functions = []
        self.classes = []
        self.imports = []

    def _pos(self, node):
        start, end = self.atok.get_text_range(node)
        return {"start": start, "end": end, "line": node.lineno, "col": node.col_offset}

    def visit_Name(self, node):
        kind = "load" if isinstance(node.ctx, ast.Load) else "assign"
        if kind == "assign":
            kind = "assign"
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

# -------------------------------# Keywords detection# -------------------------------
def extract_keywords_positions(code: str):
    """Return list of dicts: {name, start, end, line, col} for keywords."""
    keywords_positions = []
    tokens = tokenize.tokenize(BytesIO(code.encode('utf-8')).readline)
    for tok in tokens:
        tok_type = tok.type
        tok_string = tok.string
        if tok_type == tokenize.NAME and keyword.iskeyword(tok_string):
            keywords_positions.append({
                "name": tok_string,
                "start": tok.start[1] + sum(len(l) + 1 for l in code.splitlines()[:tok.start[0]-1]),
                "end": None, # we'll fill in later
                "line": tok.start[0],
                "col": tok.start[1]
            })
            # end position in absolute char offsets
            keywords_positions[-1]["end"] = keywords_positions[-1]["start"] + len(tok_string)
    return keywords_positions

# -------------------------------# PyFlakes parser# -------------------------------
def parse_pyflakes(output: str, code: str):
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
            import re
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

# -------------------------------# Combined analyzer# -------------------------------
def analyze(code: str):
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
                     "imports": visitor.imports,"keywords": keywords_positions
                     },
                "pyflakes_raw": pyflakes_raw,
                "pyflakes": pyflakes_structured
                }

def gemini_explain(code: str, static_info: str, model: str = "gemini-2.5-flash") -> str:
    prompt = f"""
    You are a Python code analysis assistant.
    Static analysis information:
    {static_info}
    Explain clearly what the following Python code does.
    Focus on high-level behavior and key operations.
    {code}
    """
    with st.expander("Prompt sent to ML"):
        st.write(prompt)
    
    # Configure Gemini API
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Error: GEMINI_API_KEY not found in .env file"
    
    genai.configure(api_key=api_key)
    model_instance = genai.GenerativeModel(model)
    response = model_instance.generate_content(prompt)
    return response.text


st.set_page_config(page_title="Code Analyzer", layout='wide')
st.title("Code Analyzer")

default_code_string = """
import math
x = 10
for i in range(5):
    if x > i:
        print("hi")
    else:
        y = i
"""

# Code editor configuration
editor_buttons = [{
    "name": "Analyze",
    "feather": "Play",
    "primary": True,
    "hasText": True,
    "showWithIcon": True,
    "commands": ["submit"],
    "style": {"bottom": "0.44rem", "right": "0.4rem"}
}]

info_bar = {
    "name": "language info",
    "css": "font-size: 14px; padding: 5px 10px;",
    "style": {"order": "1", "display": "flex", "alignItems": "center"},
    "info": [{"name": "Python", "style": {"width": "100px"}}]
}

# Code editor with syntax highlighting
response_dict = code_editor(
    default_code_string,
    height=[20, 30],
    lang="python",
    theme="github-dark",
    shortcuts="vscode",
    focus=False,
    buttons=editor_buttons,
    info=info_bar,
    props={"enableBasicAutocompletion": True, "enableLiveAutocompletion": True, "showLineNumbers": True}
)

code_string = response_dict['text'] if response_dict['text'] else default_code_string
button_pressed = response_dict['type'] == "submit"

if button_pressed:
    st.code(code_string, language="python")
    static_info = json.dumps(analyze(code_string), indent=2)
    with st.expander(label="Extracted structure"):
        st.json(static_info)
    with st.spinner(text="Code analytics in progress..."):
        explanation = gemini_explain(code_string, static_info)
        with st.expander("Answer from ML"):
            st.text(explanation)    