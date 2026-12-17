import os, time
import pandas as pd
import streamlit as st
import studio_core as core

st.set_page_config(page_title="Kahani Auto", page_icon="🎬")
st.title("🎬 Kahani Auto")
st.caption("Topic do. Script, photos, Hindi awaaz aur video khud banegi.")

with st.sidebar:
    key = st.text_input("Gemini API key", value=os.getenv("GEMINI_API_KEY", ""), type="password")
    provider = st.selectbox("Photo generator", ["pollinations", "gemini"],
                            help="pollinations: bina key ke. gemini: apni key se.")
    fmt = st.radio("Format", ["Shorts 9:16", "YouTube 16:9"])
    voice = st.selectbox("Awaaz", ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"])
    burn = st.checkbox("Subtitle video mein jodo", value=False)

W, H = (720, 1280) if fmt.startswith("Shorts") else (1280, 720)
topic = st.text_area("Kahani ka topic", "Ek ghamandi zamindar aur chatur charwahin ki kahani")
n = st.slider("Scenes", 4, 12, 8)
style = st.text_input("Photo style", "cinematic photo, Rajasthani village, golden hour, ultra realistic, 35mm")

if st.button("1) Script banao"):
    if not key:
        st.error("Sidebar mein Gemini API key daalo.")
    else:
        with st.spinner("Script ban rahi hai..."):
            title, scenes = core.write_script(topic, n, key, style)
        st.session_state.update(title=title, df=pd.DataFrame(scenes))

if "df" in st.session_state:
    st.subheader(st.session_state["title"])
    st.caption("Script yahin badal sakte ho, phir video banao.")
    df = st.data_editor(st.session_state["df"], num_rows="dynamic", use_container_width=True)
    if st.button("2) Video banao"):
        out = os.path.join("output", time.strftime("%Y%m%d_%H%M%S"))
        bar, msg = st.progress(0.0), st.empty()
        def cb(p, m):
            bar.progress(min(p, 1.0)); msg.write(m)
        try:
            final, srt = core.make_video(df.to_dict("records"), out, W, H, voice, provider, key, burn, cb)
            st.video(final)
            st.download_button("Video download", open(final, "rb"), "kahani.mp4")
            st.download_button("Subtitle (.srt)", open(srt, "rb"), "kahani.srt")
        except Exception as e:
            st.error(f"Error: {e}")
