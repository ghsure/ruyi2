import streamlit as st
import pandas as pd
import requests
import re
import os
import io
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

# ================= 配置区域 =================
API_URL = "http://hysj.haiyagroup.cn:3460/api/table-data"
FIXED_STORE_NAME = "儒意化妆品旗舰店"
GROUP_NAME = "B8"

# ================= 辅助功能 =================

def extract_date(filename):
    """从文件名提取日期"""
    match = re.search(r'(\d{1,2})\.(\d{1,2})', filename)
    if match:
        # 强制2026年，月份日期补齐两位
        return datetime(2026, int(match.group(1)), int(match.group(2))).strftime("%Y-%m-%d")
    return None

def clean_dataframe(df):
    """清理总计行和空行"""
    # 强制将所有列转为字符串，避免格式导致的解析错误
    df = df.astype(str).replace('nan', '')
    # 移除全空行
    df = df[df.apply(lambda x: x.str.strip().join('') != '', axis=1)]
    # 移除包含关键词的行
    keywords = ['总计', '合计', '汇总', '总表']
    mask = df.apply(lambda x: any(k in str(x) for k in keywords), axis=1)
    return df[~mask].reset_index(drop=True)

def create_success_image(date_str, count):
    """生成给妈妈发的绿色成功回执卡片"""
    img = Image.new('RGB', (600, 500), color=(34, 139, 34)) # 森林绿
    d = ImageDraw.Draw(img)
    
    font_size = 32
    font = None
    # 字体加载顺序：仓库里的字体 -> Windows黑体 -> Linux黑体 -> 默认
    font_paths = ["simhei.ttf", "C:/Windows/Fonts/simhei.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    
    for path in font_paths:
        if os.path.exists(path):
            try:
                font = ImageFont.truetype(path, font_size)
                break
            except:
                continue
    if not font:
        font = ImageFont.load_default()

    now_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "✅ 上传任务已完成",
        "--------------------------",
        f"业务日期: {date_str}",
        f"群组名称: {GROUP_NAME}",
        f"处理数量: {count} 条",
        f"提交时间: {now_time}",
        "--------------------------",
        "结果：后台数据更新成功",
        "（请截图保存发到群里）"
    ]
    
    y_text = 50
    for line in lines:
        d.text((60, y_text), line, fill=(255, 255, 255), font=font)
        y_text += 48
    return img

# ================= Streamlit 界面 =================

st.set_page_config(page_title="儒意上传助手", layout="wide")

st.title("🌱 儒意数据上传(一键式)")
st.markdown(f"**当前配置：** 群组 `{GROUP_NAME}` | 店铺 `{FIXED_STORE_NAME}`")

uploaded_file = st.file_uploader("📂 第一步：选择 Excel 文件 (支持 .xls 和 .xlsx)", type=['xlsx', 'xls'])

if uploaded_file:
    formatted_date = extract_date(uploaded_file.name)
    
    if not formatted_date:
        st.error("❌ 文件名里没写日期（例如1.16），请修改文件名后再重新上传。")
    else:
        try:
            # 兼容性读取逻辑：解决你遇到的 xlrd 和 openpyxl 错误
            if uploaded_file.name.endswith('.xls'):
                # 处理 .xls 文件
                df_raw = pd.read_excel(uploaded_file, header=None, engine='xlrd')
            else:
                # 处理 .xlsx 文件，增加参数忽略样式错误
                df_raw = pd.read_excel(uploaded_file, header=None, engine='openpyxl')
            
            df_cleaned = clean_dataframe(df_raw)

            # 数据映射
            upload_rows = []
            for _, row in df_cleaned.iterrows():
                # 根据您的文件，A列(0)是订单, B列(1)是旺旺, E列(4)是收货人
                if len(row) < 5: continue
                upload_rows.append({
                    "种草日期": formatted_date,
                    "店铺": FIXED_STORE_NAME,
                    "产品链接ID": "",
                    "产品链接品名": "",
                    "订单号": str(row[0]).strip(),
                    "旺旺号": str(row[1]).strip(),
                    "收货人": str(row[4]).strip(),
                    "备注": GROUP_NAME
                })

            df_final = pd.DataFrame(upload_rows)

            st.subheader("📝 第二步：核对预览")
            # 即使有错妈妈也可以在这里直接双击改格子
            edited_df = st.data_editor(df_final, use_container_width=True, num_rows="dynamic")

            st.divider()
            
            # 确认开关
            confirm = st.checkbox("我已确认：上面表格里的内容都是正确的")
            
            if st.button("🚀 好了，点这里上交", disabled=not confirm, type="primary"):
                with st.spinner("发送中，请稍后..."):
                    payload = {"data": edited_df.to_dict(orient="records")}
                    try:
                        response = requests.post(API_URL, json=payload, timeout=30)
                        if response.status_code == 200:
                            st.success("🎉 上传成功！妈妈辛苦了！")
                            st.balloons()
                            
                            # 生成回执图
                            img = create_success_image(formatted_date, len(edited_df))
                            st.image(img, caption="长按图片保存或直接截图")
                            
                            # 提供保存按钮
                            buf = io.BytesIO()
                            img.save(buf, format="PNG")
                            st.download_button("📩 点击保存回执图", buf.getvalue(), f"{formatted_date}成功.png", "image/png")
                        else:
                            st.error(f"服务器报错了：{response.status_code}")
                    except Exception as e:
                        st.error(f"网络连接失败，请检查手机网络：{e}")
                        
        except Exception as e:
            # 捕获所有读取错误并给出提示
            st.error(f"这个文件解析不了，请尝试打开它重新保存一下再传。错误：{e}")