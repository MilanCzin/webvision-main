from code_editor import code_editor
import streamlit as st

st.set_page_config(page_title="Code Editor Example", layout='wide')

st.title("Code Editor Example")

if "latest_code" not in st.session_state:
    st.session_state.latest_code = {
        "id":"", 
        "type":"",
        "lang":"",
        "text":"",
        "selected":"",
        "cursor":""
    }
    
default_code_string =  """
import math

x = 10
for i in range(5):
    if x > i:
        print("hi")
    else:
        y = i
"""

custom_btns = [
 {
   "name": "Analyze",
   "feather": "Play",
   "primary": True,
   "hasText": True,
   "showWithIcon": True,
   "alwaysOn": True,
   "commands": ["submit"],
   "style": {"top": "0.44rem", "right": "0.4rem"}
 },
 {
   "name": "Copy",
   "feather": "Copy",
   "hasText": True,
   "alwaysOn": True,
   "commands": ["copyAll"],
   "style": {"top": "0.44rem", "right": "6.4rem"}
 },
]

edited_code = code_editor(code=default_code_string, lang="python", height="300px", theme="contrast",  buttons=custom_btns)
st.write(edited_code)
st.write(st.session_state.latest_code)
if edited_code["type"] == "submit":
    if edited_code["id"] != st.session_state.latest_code["id"]:
        st.session_state.latest_code = edited_code
        st.info("Code changed.")
        st.write(st.session_state.latest_code)
        
if st.session_state.latest_code["text"]:
    with st.expander(label="Expand to check upload"):
        st.text_area(label="Uploaded text", value=st.session_state.latest_code["text"],)
