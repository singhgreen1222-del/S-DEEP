# Kahani Auto
Topic -> script (Gemini) -> photos -> Hindi awaaz (edge-tts) -> zoom/pan video (ffmpeg).

## Chalane ka tareeka
1. Python 3.10+ aur **FFmpeg** install karo (ffmpeg aur ffprobe PATH mein).
2. `pip install -r requirements.txt`
3. `export GEMINI_API_KEY=apni_key` (Windows: `set GEMINI_API_KEY=...`) ya app ke sidebar mein daalo.
4. `streamlit run app.py`

Keys kabhi code ya GitHub mein mat likhna. Image/text model ke naam badalne ho to
`GEMINI_MODEL` aur `GEMINI_IMAGE_MODEL` environment variable use karo.
Subtitle burn ke liye Noto Sans Devanagari font install hona chahiye (ya .srt YouTube par upload karo).
