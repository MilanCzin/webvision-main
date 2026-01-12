"""
Frontend Streamlit application for Python code analysis.
Provides an interactive code editor with Monaco Editor and AI-powered explanations.

Installation:
    pip install --upgrade streamlit
    pip install --upgrade pyflakes
    pip install --upgrade asttokens
    pip install --upgrade google-generativeai
    pip install --upgrade python-dotenv
    pip install --upgrade streamlit-monaco

Setup:
    1. Get your Gemini API key from: https://aistudio.google.com/app/apikey
    2. Create a .env file in the same directory with: GEMINI_API_KEY=your_api_key_here

Run:
    streamlit run frontend.py
"""

import streamlit as st
from streamlit_monaco import st_monaco
import json
from backend import analyze, gemini_explain

# Page configuration
st.set_page_config(page_title="Code Analyzer", layout='wide')

# --- CSS styling ---
st.markdown("""
    <style>
        /* Body background and font */
        .reportview-container {
            background-color: #0d1117;
            color: #b5f4a5;
            font-family: 'Courier New', monospace;
        }

        /* Header buborék */
        .header-bubble {
            background-color: #39ff14;  /* zöld buborék */
            color: black;               /* fekete szöveg */
            padding: 15px 40px;
            border-radius: 30px;
            text-align: center;
            font-size: 36px;
            font-weight: bold;
            display: block;
            margin: 20px auto 10px auto; /* középre a buborék */
            width: fit-content;          /* buborék a szöveg szélességéhez */
        }

        /* Subheader */
        .subheader {
            color: #b5f4a5;
            text-align: center;
            margin-bottom: 30px;
        }

        /* Container / Cards */
        .stContainer {
            background-color: #0b0c0f;
            padding: 15px;
            border-radius: 10px;
        }

        /* Buttons */
        div.stButton > button:first-child {
            background-color: #39ff14;
            color: black;
            border: none;
            height: 40px;
            width: 100%;
            font-weight: bold;
        }

        /* Expander header color */
        .streamlit-expanderHeader {
            color: #b5f4a5 !important;
        }
    </style>
""", unsafe_allow_html=True)

# --- Header ---
st.markdown("<div class='header-bubble'>Code Analyzer</div>", unsafe_allow_html=True)
st.markdown("<p class='subheader'>Analyze Python code with AI-powered explanations</p>", unsafe_allow_html=True)
st.divider()


# Default code sample
default_code_string = """import math
x = 10
for i in range(5):
    if x > i:
        print("hi")
    else:
        y = i
"""

# Monaco Editor with syntax highlighting
code_string = st_monaco(
    value=default_code_string,
    height="400px",
    language="python",
    theme="vs-dark",
    minimap=False
)

# Analyze button
button_pressed = st.button("🔍 Analyze Code", type="primary", use_container_width=True)

# Process code when analyze button is pressed
if button_pressed and code_string:
    st.divider()
    st.subheader("📊 Analysis Results")
    
    # Display the code being analyzed
    with st.expander("Code being analyzed", expanded=False):
        st.code(code_string, language="python")
    
    # Perform static analysis
    static_info = json.dumps(analyze(code_string), indent=2)
    with st.expander("🔍 Extracted structure"):
        st.json(static_info)
    
    # Get AI explanation
    with st.spinner(text="🤖 Code analytics in progress..."):
        prompt, explanation = gemini_explain(code_string, static_info)
        
        with st.expander("📤 Prompt sent to ML"):
            st.write(prompt)
        
        with st.expander("💡 Answer from ML", expanded=True):
            st.markdown(explanation)
