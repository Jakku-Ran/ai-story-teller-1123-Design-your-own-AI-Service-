import streamlit as st
import google.generativeai as genai
import os
import re # 引入正規表達式來處理格式

# --- 頁面設定 ---
st.set_page_config(page_title="AI 共寫故事：命運的分歧點", page_icon="✍️", layout="wide")

# --- 讀取 Secrets (API Key) ---
try:
    api_key = st.secrets["GOOGLE_API_KEY"]
except Exception as e:
    st.error("⚠️ 未偵測到 API Key！請在 .streamlit/secrets.toml 中設定 GOOGLE_API_KEY。")
    st.stop()

# --- 標題與說明 ---
st.title("✍️ AI 共寫故事：命運的分歧點")
st.markdown("這是一個互動式的故事創作服務。你輸入開頭，AI 與你共同創作，最後導向「好」與「壞」兩種不同結局。")

# --- 側邊欄 ---
with st.sidebar:
    st.header("控制台")
    st.success("✅ API Key 已連結")
    if st.button("🔄 重置故事"):
        st.session_state.clear()
        st.rerun()

# --- 核心函數 ---
def get_gemini_response(prompt, api_key):
    try:
        genai.configure(api_key=api_key)
        # 使用你測試成功的模型
        model = genai.GenerativeModel('gemini-2.5-flash') 
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        st.error(f"API 連線錯誤: {e}")
        return None

# --- 格式清理工具 (關鍵修正) ---
def clean_tags(text):
    """
    移除 AI 可能會雞婆加上去的粗體符號，例如 **[OPTIONS]** 變成 [OPTIONS]
    """
    if not text: return ""
    text = text.replace("**[CONTENT]**", "[CONTENT]")
    text = text.replace("**[OPTIONS]**", "[OPTIONS]")
    text = text.replace("**[GOOD_ENDING]**", "[GOOD_ENDING]")
    text = text.replace("**[BAD_ENDING]**", "[BAD_ENDING]")
    return text

# --- Session State 初始化 ---
if "step" not in st.session_state:
    st.session_state.step = 0 
if "story_content" not in st.session_state:
    st.session_state.story_content = [] 
if "current_options" not in st.session_state:
    st.session_state.current_options = []
if "endings_preview" not in st.session_state:
    st.session_state.endings_preview = {} 
if "final_endings" not in st.session_state:
    st.session_state.final_endings = {} 

# --- 主邏輯 ---

# [第 1 步] 故事開頭
if st.session_state.step == 0:
    user_input = st.text_area("請輸入故事開頭...", height=150, placeholder="例如：在一個沒有星星的夜晚，偵探走進了那間廢棄的鐘錶店...")
    if st.button("開始創作"):
        if user_input:
            st.session_state.story_content.append(f"**【序章】**\n{user_input}")
            
            with st.spinner("AI 正在構思第一章..."):
                prompt = f"""
                你是一個小說家。請根據以下開頭續寫故事（約 200 字，繁體中文）。
                故事開頭：{user_input}
                
                請在故事的關鍵處停下，並提供 3 個截然不同的後續發展選項。
                
                請嚴格依照以下格式輸出（標籤不要加粗體）：
                [CONTENT]
                (這裡是續寫的內容)
                [OPTIONS]
                1. (選項1內容)
                2. (選項2內容)
                3. (選項3內容)
                """
                response = get_gemini_response(prompt, api_key)
                
                # --- 格式處理 (已強化) ---
                if response:
                    response = clean_tags(response) # 先清理格式
                    
                    if "[OPTIONS]" in response:
                        parts = response.split("[OPTIONS]")
                        story_text = parts[0].replace("[CONTENT]", "").strip()
                        options_text = parts[1].strip().split("\n")
                        # 過濾掉空行，並只取前三個
                        options = [opt.strip() for opt in options_text if opt.strip()][:3]
                        
                        st.session_state.story_content.append(story_text)
                        st.session_state.current_options = options
                        st.session_state.step = 1
                        st.rerun()
                    else:
                        st.error("AI 回傳了無法解析的格式，請重試。")
                        with st.expander("查看原始回傳 (Debug)"):
                            st.code(response)

# [第 2 步 & 第 3 步] 中間續寫
elif st.session_state.step in [1, 2]:
    for content in st.session_state.story_content:
        st.markdown(content)
        st.markdown("---")
    
    st.subheader("請選擇接下來的發展：")
    
    cols = st.columns(3)
    selection = None
    
    # 安全地顯示選項
    for idx, option in enumerate(st.session_state.current_options):
        if idx < 3: # 確保不超過3個
            clean_option = option.split(".", 1)[-1].strip() if "." in option else option
            # 如果選項太長，截斷顯示在按鈕上，但在 Tooltip 顯示全文 (Streamlit 按鈕不支援 Tooltip，這裡僅做簡單處理)
            btn_label = clean_option[:20] + "..." if len(clean_option) > 20 else clean_option
            if cols[idx].button(clean_option, key=f"btn_{st.session_state.step}_{idx}"):
                selection = clean_option

    if selection:
        prompt_instruction = ""
        if st.session_state.step == 1:
            prompt_instruction = "請根據使用者的選擇續寫故事（約 200 字），並提供 3 個主題隨機的走向選項。這輪要讓劇情產生令人驚訝的「反轉」。"
        else: 
            prompt_instruction = "請根據使用者的選擇續寫故事（約 200 字）。接著，請提供 2 個最終走向預告：一個導向【好結局】，一個導向【壞結局】，每個預告約 100 字。"

        full_history = "\n".join(st.session_state.story_content)
        
        prompt = f"""
        目前的完整故事如下：
        {full_history}
        
        使用者的最新選擇是：{selection}
        
        任務：{prompt_instruction}
        
        請嚴格依照以下格式輸出（標籤不要加粗體）：
        [CONTENT]
        (這裡是續寫的內容)
        [OPTIONS]
        (若是Step 1，列出3個選項；若是Step 2，請嚴格輸出以下兩行，不要改字)：
        Good Ending Preview: (好結局預告內容)
        Bad Ending Preview: (壞結局預告內容)
        """
        
        with st.spinner("AI 正在撰寫..."):
            response = get_gemini_response(prompt, api_key)
            if response:
                response = clean_tags(response) # 清理格式
                
                if "[OPTIONS]" in response:
                    parts = response.split("[OPTIONS]")
                    story_text = parts[0].replace("[CONTENT]", "").strip()
                    
                    st.session_state.story_content.append(f"**【選擇：{selection}】**")
                    st.session_state.story_content.append(story_text)
                    
                    options_part = parts[1].strip()
                    
                    if st.session_state.step == 1:
                        options = [opt.strip() for opt in options_part.split("\n") if opt.strip()][:3]
                        st.session_state.current_options = options
                        st.session_state.step = 2
                    else:
                        # 解析預告 (更寬容的解析方式)
                        previews = {}
                        lines = options_part.split("\n")
                        for line in lines:
                            # 去除粗體與空白
                            clean_line = line.replace("**", "").strip()
                            if "Good Ending Preview:" in clean_line:
                                previews["good"] = clean_line.replace("Good Ending Preview:", "").strip()
                            elif "Bad Ending Preview:" in clean_line:
                                previews["bad"] = clean_line.replace("Bad Ending Preview:", "").strip()
                        
                        # 如果解析失敗，放入預設文字以免報錯
                        if "good" not in previews: previews["good"] = "（AI 未能正確生成預告，請直接體驗）"
                        if "bad" not in previews: previews["bad"] = "（AI 未能正確生成預告，請直接體驗）"

                        st.session_state.endings_preview = previews
                        st.session_state.step = 3
                    st.rerun()
                else:
                     st.error("AI 回傳格式異常。")
                     st.code(response)

# [第 4 步] 結局預告選擇
elif st.session_state.step == 3:
    for content in st.session_state.story_content:
        st.markdown(content)
        st.markdown("---")
        
    st.subheader("故事即將結束，請選擇你的命運：")
    col1, col2 = st.columns(2)
    
    with col1:
        st.info("✨ 好結局預告")
        st.write(st.session_state.endings_preview.get("good", "讀取中..."))
        if st.button("選擇【好結局】"):
            st.session_state.selected_ending_type = "good"
            st.session_state.step = 4
            st.rerun()
            
    with col2:
        st.error("💀 壞結局預告")
        st.write(st.session_state.endings_preview.get("bad", "讀取中..."))
        if st.button("選擇【壞結局】"):
            st.session_state.selected_ending_type = "bad"
            st.session_state.step = 4
            st.rerun()

# [第 5-7 步] 生成最終章與匯出
elif st.session_state.step == 4:
    if not st.session_state.final_endings:
        full_history = "\n".join(st.session_state.story_content)
        
        with st.spinner("正在為您撰寫最終大結局 (500字)..."):
            prompt = f"""
            目前的完整故事如下：
            {full_history}
            
            請分別撰寫兩個完整的 500 字結局：
            1. 基於預告 "{st.session_state.endings_preview.get('good')}" 的好結局。
            2. 基於預告 "{st.session_state.endings_preview.get('bad')}" 的壞結局。
            
            請嚴格依照以下格式輸出（標籤不要加粗體）：
            [GOOD_ENDING]
            (完整500字好結局)
            [BAD_ENDING]
            (完整500字壞結局)
            """
            
            response = get_gemini_response(prompt, api_key)
            if response:
                response = clean_tags(response) # 清理格式
                
                if "[BAD_ENDING]" in response:
                    parts = response.split("[BAD_ENDING]")
                    good_ending = parts[0].replace("[GOOD_ENDING]", "").strip()
                    bad_ending = parts[1].strip()
                    st.session_state.final_endings = {"good": good_ending, "bad": bad_ending}
                else:
                    st.error("結局生成格式異常，嘗試手動救援...")
                    st.session_state.final_endings = {"good": response, "bad": "（生成失敗）"}
    
    if st.session_state.final_endings:
        st.success("故事已完成！")
        tab1, tab2 = st.tabs(["🌟 你選擇的結局", "👁️ 另一種可能性"])
        
        chosen_type = st.session_state.selected_ending_type
        other_type = "bad" if chosen_type == "good" else "good"
        chosen_label = "好結局" if chosen_type == "good" else "壞結局"
        other_label = "壞結局" if chosen_type == "good" else "好結局"

        def get_full_markdown(ending_text, ending_type):
            md = "# AI 共寫故事：命運的分歧點\n\n"
            md += "\n\n".join(st.session_state.story_content)
            md += f"\n\n## 最終章：{ending_type}\n\n"
            md += ending_text
            return md

        with tab1:
            st.header(f"最終章 ({chosen_label})")
            st.write(st.session_state.final_endings[chosen_type])
            st.download_button(
                label="📥 下載這個故事 (.md)",
                data=get_full_markdown(st.session_state.final_endings[chosen_type], chosen_label),
                file_name=f"story_{chosen_type}_ending.md",
                mime="text/markdown"
            )

        with tab2:
            st.header(f"如果當時... ({other_label})")
            st.warning(f"這是你未選擇的{other_label}...")
            st.write(st.session_state.final_endings[other_type])
            st.download_button(
                label="📥 下載另一種結局 (.md)",
                data=get_full_markdown(st.session_state.final_endings[other_type], other_label),
                file_name=f"story_{other_type}_ending.md",
                mime="text/markdown"
            )