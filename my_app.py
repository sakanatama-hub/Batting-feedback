import base64
import datetime
import html as _html
import random
import re
import unicodedata
from zoneinfo import ZoneInfo
import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
from sklearn.neighbors import KNeighborsClassifier
from sklearn.utils.validation import check_is_fitted
import streamlit as st

# --- 基本設定 ---
PW = "1189"
# 管理者パスワード（Streamlit secrets の ADMIN_PASSWORD があればそちらを優先）
ADMIN_PW = str(st.secrets.get("ADMIN_PASSWORD", "11895589"))
GITHUB_USER = "sakanatama-hub"
GITHUB_REPO = "Batting-feedback"
GITHUB_FILE_PATH = "data.csv"
GITHUB_GAME_FILE_PATH = "game_data.csv"
GITHUB_TOKEN = st.secrets["GITHUB_TOKEN"]

# --- ストライクゾーン定義 (cm) ---
SZ_X_MIN, SZ_X_MAX = -28.8, 28.8
SZ_X_TH1, SZ_X_TH2 = -9.6, 9.6
SZ_Y_MIN, SZ_Y_MAX = 45.0, 110.0
SZ_Y_TH1, SZ_Y_TH2 = 66.6, 88.3

PLAYER_HANDS = {
    "#1 熊田 任洋": "左",
    "#2 逢澤 崚介": "左",
    "#3 三塚 武蔵": "左",
    "#4 北村 祥治": "右",
    "#5 前田 健伸": "左",
    "#6 佐藤 勇基": "右",
    "#7 西村 友哉": "右",
    "#8 和田 佳大": "左",
    "#9 今泉 颯太": "右",
    "#10 福井 章吾": "左",
    "#11 大栄 陽斗": "左",
    "#22 高祖 健輔": "左",
    "#23 箱山 遥人": "右",
    "#24 坂巻 尚哉": "右",
    "#26 西村 彰浩": "左",
    "#27 小畑 尋規": "右",
    "#28 宮崎 仁斗": "右",
    "#29 徳本 健太朗": "左",
    "#39 柳 元珍": "左",
    "#99 尾瀬 雄大": "左",
    "#33 網谷 圭将": "右",
    "#35 永濱 晃汰": "左",
}
PLAYERS = list(PLAYER_HANDS.keys())

PLAYER_PHOTOS = {
    "#1 熊田 任洋": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/1%20%E7%86%8A%E7%94%B0.png",
    "#2 逢澤 崚介": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/2%20%E9%80%A2%E6%BE%A4.png",
    "#3 三塚 武蔵": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/3%20%E4%B8%89%E5%A1%9A.png",
    "#4 北村 祥治": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/4%20%E5%8C%97%E6%9D%91.png",
    "#5 前田 健伸": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/5%20%E5%89%8D%E7%94%B0.png",
    "#6 佐藤 勇基": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/6%20%E4%BD%90%E8%97%A4.png",
    "#7 西村 友哉": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/7%20%E5%8F%8B%E5%93%89.png",
    "#8 和田 佳大": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/8%20%E5%92%8C%E7%94%B0.png",
    "#9 今泉 颯太": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/9%20%E4%BB%8A%E6%B3%89.png",
    "#10 福井 章吾": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/10%20%E7%A6%8F%E4%BA%95.png",
    "#11 大栄 陽斗": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/11%20%E5%A4%A7%E6%A0%84.png",
    "#22 高祖 健輔": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/22%20%E9%AB%98%E7%A5%96.png",
    "#23 箱山 遥人": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/23%20%E7%AE%B1%E5%B1%B1.png",
    "#24 坂巻 尚哉": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/24%20%E5%9D%82%E5%B7%BB.png",
    "#26 西村 彰浩": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/26%20%E5%BD%B0%E6%B5%A9.png",
    "#27 小畑 尋規": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/27%20%E5%B0%8F%E7%95%91.png",
    "#28 宮崎 仁斗": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/28%20%E5%AE%AE%E5%B4%8E.png",
    "#29 徳本 健太朗": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/29%20%E5%BE%B3%E6%9C%AC.png",
    "#39 柳 元珍": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/39%20%E6%9F%B3.png",
    "#99 尾瀬 雄大": "https://raw.githubusercontent.com/sakanatama-hub/Batting-feedback/main/.devcontainer/99%20%E5%B0%BE%E7%80%AC.png",
}


def _to_raw_github_url(url: str) -> str:
    if not url:
        return ""
    return url.replace(
        "https://github.com/", "https://raw.githubusercontent.com/"
    ).replace("/blob/", "/")


def _get_player_photo_url(player: str) -> str:
    if player in PLAYER_PHOTOS:
        return _to_raw_github_url(PLAYER_PHOTOS[player])
    m = re.match(r"^(#\d+)\s+", str(player).strip())
    if m:
        prefix = m.group(1) + " "
        for k, v in PLAYER_PHOTOS.items():
            if k.startswith(prefix):
                return _to_raw_github_url(v)
    return ""


def _resolve_player_option(target_player: str, candidates: list[str]) -> str:
    if not target_player or not candidates:
        return target_player
    if target_player in candidates:
        return target_player
    m = re.match(r"^(#\d+)\b", str(target_player).strip())
    if m:
        prefix = m.group(1) + " "
        for c in candidates:
            if str(c).startswith(prefix):
                return c
    return target_player


@st.cache_data(ttl=3600, show_spinner=False)
def _fetch_photo_data_uri(photo_url: str) -> str:
    if not photo_url:
        return ""
    try:
        resp = requests.get(photo_url, timeout=6)
        if resp.status_code == 200 and resp.content:
            mime = (
                "image/jpeg"
                if photo_url.lower().endswith((".jpg", ".jpeg"))
                else "image/png"
            )
            b64_img = base64.b64encode(resp.content).decode()
            return f"data:{mime};base64,{b64_img}"
    except Exception:
        return ""
    return ""


# --- モデルが学習済み(fitted)か確認するヘルパー関数 ---
def is_model_fitted(model):
    if model is None:
        return False
    try:
        check_is_fitted(model)
        return True
    except Exception:
        return False


# --- バックアップ（フォールバック）用 KNN モデル生成関数 ---
def create_fallback_knn_model():
    """pklファイルが未学習または破損している場合に自動生成する打球データモデル"""
    X_data = []
    y_data = []
    for spd in range(40, 120, 3):
        for ang in range(-20, 60, 2):
            X_data.append([spd, ang])
            if spd >= 95 and 22 <= ang <= 35:
                y_data.append("HR")
            elif spd >= 90 and 10 <= ang <= 25:
                if spd >= 102 and 15 <= ang <= 28:
                    y_data.append("2B")
                else:
                    y_data.append("1B")
            elif spd >= 75 and 10 <= ang <= 25:
                y_data.append("1B")
            elif spd >= 92 and 25 < ang <= 40:
                y_data.append("2B")
            elif spd >= 85 and 12 <= ang <= 22:
                y_data.append("1B")
            else:
                y_data.append("OUT")
    knn = KNeighborsClassifier(n_neighbors=15, weights="distance")
    knn.fit(X_data, y_data)
    return knn


# --- MLモデル (xwOBA / xBA) 読み込み ---
@st.cache_resource
def load_knn_model():
    model = None
    loaded_from_pkl = False
    try:
        model = joblib.load("xwoba_knn_model.pkl")
        if is_model_fitted(model):
            loaded_from_pkl = True
    except Exception:
        model = None
    if not loaded_from_pkl or not is_model_fitted(model):
        model = create_fallback_knn_model()
    return model


def calculate_xwoba_xba_df(df, model):
    """打球速度(km/h)と打球角度からmphへ変換し、xwOBAおよびxBAを予測してDFに追加する関数"""
    if df.empty or model is None:
        df["xwOBA"] = np.nan
        df["xBA"] = np.nan
        return df
    speed_col = next(
        (
            c
            for c in [
                "打球速度",
                "ExitVelocity",
                "Exit Speed",
                "Ball Speed",
                "Exit_Speed",
            ]
            if c in df.columns
        ),
        None,
    )
    angle_col = next(
        (
            c
            for c in [
                "打球角度",
                "LaunchAngle",
                "Launch Angle",
                "Angle",
                "Launch_Angle",
            ]
            if c in df.columns
        ),
        None,
    )
    if not speed_col or not angle_col:
        df["xwOBA"] = np.nan
        df["xBA"] = np.nan
        return df
    speed_raw = (
        df[speed_col]
        .astype(str)
        .str.replace("km/h", "", case=False)
        .str.replace("kmh", "", case=False)
        .str.strip()
    )
    angle_raw = df[angle_col].astype(str).str.replace("°", "").str.strip()
    speed_kph = pd.to_numeric(speed_raw, errors="coerce")
    angle = pd.to_numeric(angle_raw, errors="coerce")
    valid_mask = speed_kph.notna() & angle.notna()
    xwoba_list = [np.nan] * len(df)
    xba_list = [np.nan] * len(df)
    if valid_mask.any():
        speed_mph = speed_kph[valid_mask].values * 0.621371
        angle_vals = angle[valid_mask].values
        features = np.column_stack((speed_mph, angle_vals))
        try:
            probs = model.predict_proba(features)
            classes = list(model.classes_)

            def get_class_prob(target_names):
                for name in target_names:
                    if name in classes:
                        return probs[:, classes.index(name)]
                return np.zeros(len(features))

            p_1B = get_class_prob(["1B", "single"])
            p_2B = get_class_prob(["2B", "double"])
            p_3B = get_class_prob(["3B", "triple"])
            p_HR = get_class_prob(["HR", "home_run"])
            W_1B, W_2B, W_3B, W_HR = 0.88, 1.25, 1.58, 2.05
            xba_preds = p_1B + p_2B + p_3B + p_HR
            xwoba_preds = (p_1B * W_1B) + (p_2B * W_2B) + (p_3B * W_3B) + (p_HR * W_HR)
            idx = 0
            for i, is_valid in enumerate(valid_mask):
                if is_valid:
                    xwoba_list[i] = xwoba_preds[idx]
                    xba_list[i] = xba_preds[idx]
                    idx += 1
        except Exception as pred_err:
            st.error(f"⚠️ xwOBA/xBA の予測計算中にエラーが発生しました: {pred_err}")
    df["xwOBA"] = xwoba_list
    df["xBA"] = xba_list
    return df


# --- コース文字列を座標に変換する関数 ---
def convert_course_to_coord(course_str):
    if pd.isna(course_str):
        return None, None
    course_str = str(course_str)
    x = -19.2 if "内" in course_str else (19.2 if "外" in course_str else 0)
    y = 99.1 if "高め" in course_str else (55.8 if "低め" in course_str else 77.5)
    return x, y


# --- GitHub連携関数 ---
def load_data_from_github(path):
    url = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/{path}?nocache={datetime.datetime.now().timestamp()}"
    try:
        df = pd.read_csv(url, dtype=str)
        df.columns = df.columns.str.strip()
        return df
    except Exception:
        return pd.DataFrame()


def save_to_github(new_df, path):
    url = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/contents/{path}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    res = requests.get(url, headers=headers)
    sha = res.json().get("sha") if res.status_code == 200 else None
    save_df = new_df.copy()
    for col in save_df.columns:
        save_df[col] = save_df[col].astype(str).replace("nan", "").replace("NaT", "")
    csv_content = save_df.to_csv(index=False)
    b64_content = base64.b64encode(csv_content.encode("utf-8-sig")).decode()
    data = {
        "message": f"Update data {datetime.datetime.now()}",
        "content": b64_content,
    }
    if sha:
        data["sha"] = sha
    put_res = requests.put(url, headers=headers, json=data)
    return (
        (True, "成功")
        if put_res.status_code in [200, 201]
        else (False, f"エラー {put_res.status_code}")
    )


# --- 共通ユーティリティ (色定義) ---
def get_color(val, metric_name, row_idx=None, eff_val=None):
    if val == 0 or pd.isna(val):
        return "rgba(255, 255, 255, 0.1)", "white"
    if "xwOBA" in metric_name:
        if val >= 0.360:
            return "rgba(255, 0, 0, 0.9)", "white"
        elif val >= 0.330:
            return "rgba(255, 182, 193, 0.9)", "black"
        elif val >= 0.300:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif val >= 0.270:
            return "rgba(173, 216, 230, 0.9)", "black"
        else:
            return "rgba(0, 0, 255, 0.9)", "white"
    if "xBA" in metric_name:
        if val >= 0.300:
            return "rgba(255, 0, 0, 0.9)", "white"
        elif val >= 0.270:
            return "rgba(255, 182, 193, 0.9)", "black"
        elif val >= 0.240:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif val >= 0.210:
            return "rgba(173, 216, 230, 0.9)", "black"
        else:
            return "rgba(0, 0, 255, 0.9)", "white"
    white_metrics = ["バット角度", "バットの角度", "打球方向", "飛距離"]
    if any(m in metric_name for m in white_metrics):
        return "#FFFFFF", "black"
    if "打球角度" in metric_name:
        center = 15.0
        if 8.0 <= val <= 22.0:
            dist = abs(val - center)
            intensity = 1.0 - (dist / 7.0)
            gb_val = int(255 * (1 - intensity))
            return (
                f"rgba(255, {gb_val}, {gb_val}, 0.9)",
                "white" if intensity > 0.5 else "black",
            )
        elif val < 8.0:
            dist = min(abs(8.0 - val), 15.0)
            intensity = dist / 15.0
            rb_val = int(255 * (1 - intensity))
            return f"rgba({rb_val}, 255, {rb_val}, 0.9)", "black"
        else:
            dist = min(abs(val - 22.0), 15.0)
            intensity = dist / 15.0
            rg_val = int(255 * (1 - intensity))
            return (
                f"rgba({rg_val}, {rg_val}, 255, 0.9)",
                "white" if intensity > 0.5 else "black",
            )
    if "打球速度" in metric_name:
        if val < 140:
            return "rgba(0, 0, 255, 0.9)", "white"
        elif 140 <= val < 145:
            return "rgba(173, 216, 230, 0.9)", "black"
        elif 145 <= val <= 152:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif 153 <= val <= 160:
            return "rgba(255, 182, 193, 0.9)", "black"
        else:
            return "rgba(255, 0, 0, 0.9)", "white"
    if "手の最大スピード" in metric_name:
        eff = eff_val if eff_val is not None else val
        if eff < 2.7:
            return "rgba(0, 128, 0, 0.9)", "white"
        elif eff < 3.0:
            return "rgba(144, 238, 144, 0.9)", "black"
        elif 3.0 <= eff <= 3.2:
            dist = abs(eff - 3.1)
            intensity = 1.0 - (dist / 0.1) if dist <= 0.1 else 0.0
            gb_val = int(255 * (1 - intensity))
            return (
                f"rgba(255, {gb_val}, {gb_val}, 0.9)",
                "white" if intensity > 0.5 else "black",
            )
        elif eff <= 3.4:
            return "rgba(173, 216, 230, 0.9)", "black"
        else:
            return "rgba(0, 0, 255, 0.9)", "white"
    if "パワー" in metric_name:
        if val < 3:
            return "rgba(0, 0, 255, 0.9)", "white"
        elif val <= 3.5:
            return "rgba(173, 216, 230, 0.9)", "black"
        elif val <= 4:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif val <= 4.5:
            return "rgba(255, 182, 193, 0.9)", "black"
        else:
            return "rgba(255, 0, 0, 0.9)", "white"
    if "体の回転によるバットの加速の大きさ" in metric_name:
        if val <= 5:
            return "rgba(0, 0, 255, 0.9)", "white"
        elif val <= 10:
            return "rgba(173, 216, 230, 0.9)", "black"
        elif val <= 14:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif val <= 20:
            return "rgba(255, 182, 193, 0.9)", "black"
        else:
            return "rgba(255, 0, 0, 0.9)", "white"
    if "アッパースイング度" in metric_name and row_idx is not None:
        if row_idx == 0:
            base, low, high = 6.5, 3.0, 10.0
        elif row_idx == 1:
            base, low, high = 11.5, 8.0, 15.0
        else:
            base, low, high = 15.0, 10.0, 20.0
        if low <= val <= high:
            intensity = 1.0 - (abs(val - base) / ((high - low) / 2))
            return (
                f"rgba(255, {int(255*(1-intensity))}, {int(255*(1-intensity))}, 0.9)",
                "black",
            )
        elif val < low:
            intensity = min((low - val) / 15.0, 1.0)
            return (
                f"rgba({int(255*(1-intensity))}, 255, {int(255*(1-intensity))}, 0.9)",
                "black",
            )
        else:
            intensity = min((val - high) / 15.0, 1.0)
            return (
                f"rgba({int(255*(1-intensity))}, {int(255*(1-intensity))}, 255, 0.9)",
                "black",
            )
    if "バットスピード" in metric_name:
        if val < 100:
            return "rgba(0, 0, 255, 0.9)", "white"
        elif 100 <= val <= 110:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif 110 < val < 120:
            intensity = (val - 110) / 10
            gb_val = int(255 * (1 - intensity))
            return (
                f"rgba(255, {gb_val}, {gb_val}, 0.9)",
                "black" if intensity < 0.6 else "white",
            )
        else:
            return "rgba(255, 0, 0, 0.9)", "white"
    if "スイング時間" in metric_name:
        if val < 0.14:
            return "rgba(255, 0, 0, 0.9)", "white"
        elif 0.14 <= val < 0.15:
            return "rgba(255, 180, 180, 0.9)", "black"
        elif 0.15 <= val < 0.16:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif 0.16 <= val < 0.17:
            return "rgba(180, 180, 255, 0.9)", "black"
        else:
            return "rgba(0, 0, 255, 0.9)", "white"
    base, sensitivity = 105, 30
    diff = val - base
    intensity = min(abs(diff) / sensitivity, 1.0)
    color = (
        f"rgba(255, {int(255*(1-intensity))}, {int(255*(1-intensity))}, 0.9)"
        if diff > 0
        else f"rgba({int(255*(1-intensity))}, {int(255*(1-intensity))}, 255, 0.9)"
    )
    f_color = "black" if intensity < 0.4 else "white"
    return color, f_color


def get_3x3_grid(df, metric):
    grid = np.zeros((3, 3))
    counts = np.zeros((3, 3))
    eff_grid = np.zeros((3, 3))
    if metric not in df.columns:
        return grid, None
    df_c = df.copy()
    df_c["StrikeZoneX"] = pd.to_numeric(df_c["StrikeZoneX"], errors="coerce")
    df_c["StrikeZoneY"] = pd.to_numeric(df_c["StrikeZoneY"], errors="coerce")
    is_hand = "手の最大スピード" in metric and "バットスピード (km/h)" in df_c.columns
    df_c[metric] = pd.to_numeric(df_c[metric], errors="coerce")
    if is_hand:
        df_c["eff_calc"] = (
            pd.to_numeric(df_c["バットスピード (km/h)"], errors="coerce") / df_c[metric]
        )
    valid = df_c.dropna(subset=["StrikeZoneX", "StrikeZoneY", metric])
    for _, row in valid.iterrows():
        c = (
            0
            if row["StrikeZoneX"] < SZ_X_TH1
            else 1
            if row["StrikeZoneX"] <= SZ_X_TH2
            else 2
        )
        r = (
            0
            if row["StrikeZoneY"] > SZ_Y_TH2
            else 1
            if row["StrikeZoneY"] > SZ_Y_TH1
            else 2
        )
        grid[r, c] += row[metric]
        counts[r, c] += 1
        if is_hand:
            eff_grid[r, c] += row["eff_calc"]
    return (
        np.where(counts > 0, grid / counts, 0),
        (np.where(counts > 0, eff_grid / counts, 0) if is_hand else None),
    )


# --- 背番号ソート用関数 ---
def sort_players_by_number(player_list):
    def extract_num(s):
        match = re.search(r"#(\d+)", s)
        return int(match.group(1)) if match else 999

    return sorted(player_list, key=extract_num)


# =========================================================
# 🏠 ホームタブ（チーム概況 / 記録更新 / 連続1位 / ランキング）
# =========================================================
HOME_METRICS = [
    ("バットスピード", "バットスピード", False, 1, "km/h"),
    ("スイング時間", "スイング時間", True, 3, "秒"),
    ("打球速度", "打球速度", False, 1, "km/h"),
    ("xwOBA", "xwOBA", False, 3, ""),
    ("xBA", "xBA", False, 3, ""),
    ("飛距離", "飛距離", False, 1, ""),
    ("パワー", "パワー", False, 2, ""),
    ("体の回転によるバットの加速の大きさ", "回転によるバット加速", False, 1, ""),
]
HOME_KPI_LABELS = ["バットスピード", "スイング時間", "打球速度", "xwOBA"]
HOME_KPI_STYLES = {
    "バットスピード": ("⚡", "linear-gradient(145deg,#1d4ed8,#0f172a)", "#60a5fa"),
    "スイング時間": ("⏱️", "linear-gradient(145deg,#0f766e,#0f172a)", "#2dd4bf"),
    "打球速度": ("🚀", "linear-gradient(145deg,#b91c1c,#0f172a)", "#f87171"),
    "xwOBA": ("🎯", "linear-gradient(145deg,#b45309,#0f172a)", "#fbbf24"),
}
HOME_FIXED_TOP3 = ["バットスピード", "スイング時間", "アッパースイング度"]
HOME_RANDOM_COUNT = 1
UPPER_KEY = "アッパースイング度"
HOME_TICKER_MAX = 12
HOME_MIN_SWINGS_DEFAULT = 20
HOME_DEFAULT_PERIOD = "直近30日"
HOME_FIXED_CONDS = ["1BT", "BP", "SBT"]
JST = ZoneInfo("Asia/Tokyo")


def _fmt_val(v, digits, unit=""):
    if v is None or pd.isna(v):
        return "-"
    return f"{v:.{digits}f}{(' ' + unit) if unit else ''}"


def _esc(s):
    return _html.escape(str(s))


def _short_name(player):
    return _esc(player)


def _resolve_col(columns, key):
    cols = [str(c) for c in columns]
    for c in cols:
        if c.startswith(key):
            return c
    for c in cols:
        if key in c:
            return c
    return None


def _to_num(series):
    return pd.to_numeric(
        series.astype(str)
        .str.replace("km/h", "", case=False)
        .str.replace("kmh", "", case=False)
        .str.replace("°", "")
        .str.strip(),
        errors="coerce",
    )


@st.cache_data(show_spinner=False)
def prepare_home_data(df, _model):
    """練習データを「選手×日付×指標」の数値DFに整形する。xwOBA/xBAもここで計算。"""
    if df is None or df.empty:
        return pd.DataFrame(), {}
    d = calculate_xwoba_xba_df(df.copy(), _model)
    player_col = "Player Name" if "Player Name" in d.columns else d.columns[-1]
    cond_col = (
        "スイング条件"
        if "スイング条件" in d.columns
        else ("スイング条件_str" if "スイング条件_str" in d.columns else None)
    )
    day = pd.to_datetime(
        d["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0],
        errors="coerce",
    )
    tidy = pd.DataFrame({"player": d[player_col].astype(str), "Day": day})
    tidy["cond"] = (
        d[cond_col].fillna("未設定").astype(str).str.strip() if cond_col else "未設定"
    )
    meta = {}
    for key, label, smaller, digits, unit in HOME_METRICS:
        col = _resolve_col(d.columns, key)
        if col is None:
            continue
        vals = _to_num(d[col])
        if vals.dropna().empty:
            continue
        tidy[label] = vals
        meta[label] = dict(smaller=smaller, digits=digits, unit=unit)
    up_col = _resolve_col(d.columns, UPPER_KEY)
    if up_col is not None:
        tidy["_upper"] = _to_num(d[up_col])
        tidy["_zoneY"] = (
            pd.to_numeric(d["StrikeZoneY"], errors="coerce")
            if "StrikeZoneY" in d.columns
            else np.nan
        )
    tidy = tidy.dropna(subset=["Day"])
    tidy = tidy[tidy["player"].notna() & (tidy["player"] != "nan")].copy()
    tidy["Week"] = tidy["Day"] - pd.to_timedelta(tidy["Day"].dt.weekday, unit="D")
    return tidy, meta


NAV_CSS = """
<style>
[data-testid="stSidebarCollapsedControl"] button,
[data-testid="stExpandSidebarButton"]{
  background:#0b3d91 !important;border-radius:10px !important;
  width:44px;height:44px;box-shadow:0 2px 8px rgba(0,0,0,.35);}
[data-testid="stSidebarCollapsedControl"] button *,
[data-testid="stExpandSidebarButton"] *{display:none !important;}
[data-testid="stSidebarCollapsedControl"] button::after,
[data-testid="stExpandSidebarButton"]::after{
  content:"☰";color:#fff;font-size:26px;line-height:44px;display:block;text-align:center;}
section[data-testid="stSidebar"] div[role="radiogroup"] label{
  padding:10px 8px;border-radius:10px;font-size:1.05rem;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover{background:rgba(120,160,255,.15);}
</style>
"""


def team_value(tidy, label, min_swings=1):
    g = tidy.dropna(subset=[label]).groupby("player")[label].agg(["mean", "count"])
    g = g[g["count"] >= min_swings]
    return g["mean"].mean() if not g.empty else np.nan


def player_table(tidy, label, smaller, min_swings):
    g = tidy.dropna(subset=[label]).groupby("player")[label].agg(
        平均="mean", ベスト=("min" if smaller else "max"), スイング数="count"
    )
    return g[g["スイング数"] >= min_swings].reset_index()


def find_records(tidy, meta, target_day):
    today = tidy[tidy["Day"] == target_day]
    prev = tidy[tidy["Day"] < target_day]
    out = []
    if today.empty or prev.empty:
        return out
    for label, m in meta.items():
        agg = "min" if m["smaller"] else "max"
        t = today.groupby("player")[label].agg(agg).dropna()
        p = prev.groupby("player")[label].agg(agg).dropna()
        if t.empty or p.empty:
            continue
        team_prev = p.min() if m["smaller"] else p.max()
        for player, val in t.items():
            if player not in p.index:
                continue
            pb = p[player]
            improved = val < pb if m["smaller"] else val > pb
            if not improved or round(val, m["digits"]) == round(pb, m["digits"]):
                continue
            team_rec = val < team_prev if m["smaller"] else val > team_prev
            gain = abs(val - pb) / abs(pb) if pb else 0
            out.append(
                dict(
                    player=player,
                    label=label,
                    new=val,
                    old=pb,
                    team=bool(team_rec),
                    gain=gain,
                )
            )
    out.sort(key=lambda r: (not r["team"], -r["gain"]))
    return out


def upper_hit_series(df):
    v, y = df["_upper"], df["_zoneY"]
    lo = np.where(y > SZ_Y_TH2, 3.0, np.where(y > SZ_Y_TH1, 8.0, 10.0))
    hi = np.where(y > SZ_Y_TH2, 10.0, np.where(y > SZ_Y_TH1, 15.0, 20.0))
    hit = ((v >= lo) & (v <= hi)).astype(float)
    return hit.where(v.notna() & y.notna())


def top3_for(cur, label, meta, min_swings):
    if label == UPPER_KEY:
        if "_upper" not in cur.columns:
            return [], ""
        tmp = cur.assign(hit=upper_hit_series(cur)).dropna(subset=["hit"])
        g = tmp.groupby("player")["hit"].agg(["mean", "count"])
        g = g[g["count"] >= min_swings].sort_values("mean", ascending=False).head(3)
        return [(p, f"{v * 100:.1f}%") for p, v in g["mean"].items()], "理想範囲への的中率"
    m = meta[label]
    t = player_table(cur, label, m["smaller"], min_swings)
    t = t.sort_values("平均", ascending=m["smaller"]).head(3)
    rows = [
        (r["player"], _fmt_val(r["平均"], m["digits"], m["unit"]))
        for _, r in t.iterrows()
    ]
    return rows, "平均" + ("（小さいほど上位）" if m["smaller"] else "")


def top3_card(title, sub, rows, random_badge=False):
    medals = ["🥇", "🥈", "🥉"]
    badge = "<span class='hm-badge'>🎲 今日の注目指標</span>" if random_badge else ""
    body = "".join(
        f"<div class='hm-row'><span>{medals[i]} {_short_name(p)}</span>"
        f"<b>{_esc(v)}</b></div>"
        for i, (p, v) in enumerate(rows)
    ) or "<div class='hm-sub'>対象データがありません</div>"
    return (
        f"<div class='hm-card hm-top'><div class='hm-title'>{_esc(title)}{badge}</div>"
        f"<div class='hm-sub' style='margin-bottom:6px'>{_esc(sub)}</div>{body}</div>"
    )


def weekly_leaders(tidy, label, smaller, min_swings):
    w = (
        tidy.dropna(subset=[label])
        .groupby(["Week", "player"])[label]
        .agg(["mean", "count"])
        .reset_index()
    )
    w = w[w["count"] >= min_swings]
    leaders = []
    for week, grp in w.groupby("Week"):
        if len(grp) < 2:
            continue
        row = grp.loc[grp["mean"].idxmin() if smaller else grp["mean"].idxmax()]
        leaders.append((week, row["player"], row["mean"]))
    leaders.sort(key=lambda x: x[0])
    return leaders


def current_streak(leaders):
    if not leaders:
        return None
    last_player = leaders[-1][1]
    n = 0
    for _, pl, _ in reversed(leaders):
        if pl == last_player:
            n += 1
        else:
            break
    return dict(player=last_player, weeks=n, week=leaders[-1][0], value=leaders[-1][2])


HOME_CSS = """
<style>
.hm-card{border-radius:14px;padding:14px 18px;margin:8px 0;color:#fff;
  box-shadow:0 2px 8px rgba(0,0,0,.25);line-height:1.5}
.hm-card .hm-title{font-size:.8rem;opacity:.9;letter-spacing:.04em}
.hm-card .hm-main{font-size:1.15rem;font-weight:700}
.hm-card .hm-sub{font-size:.85rem;opacity:.92}
.hm-rec{background:linear-gradient(135deg,#1f6feb,#0b3d91)}
.hm-team{background:linear-gradient(135deg,#f5a623,#d35400)}
.hm-streak{background:linear-gradient(135deg,#e74c3c,#8e1b10)}
.hm-king{background:linear-gradient(135deg,#2c3e50,#1b2631)}
.hm-top{background:linear-gradient(135deg,#243b55,#141e30)}
.hm-top .hm-title{font-size:1rem;font-weight:700;opacity:1}
.hm-row{display:flex;justify-content:space-between;gap:8px;padding:5px 0;
  border-top:1px solid rgba(255,255,255,.15);font-size:.95rem}
.hm-badge{display:inline-block;background:rgba(255,255,255,.22);border-radius:999px;
  padding:1px 10px;font-size:.75rem;margin-left:6px}
.hm-photo-tile{background:rgba(15,23,42,.85);border-radius:10px;overflow:hidden;
  border:1px solid rgba(255,255,255,.14);text-align:center;margin-bottom:4px}
.hm-photo-tile img{width:100%;height:118px;object-fit:cover;object-position:top;display:block}
.hm-photo-label{padding:4px 6px;font-size:.78rem;font-weight:700;color:#fff;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hm-hero-title{font-size:2.2rem;font-weight:800;letter-spacing:.02em;
  margin:4px 0 8px;line-height:1.15}
.hm-kpi-card{position:relative;overflow:hidden;border-radius:16px;padding:16px 18px;
  color:#fff;border:1px solid rgba(255,255,255,.16);
  box-shadow:0 8px 20px rgba(0,0,0,.28);min-height:132px;
  display:flex;flex-direction:column;justify-content:space-between}
.hm-kpi-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.hm-kpi-label{font-size:.82rem;font-weight:700;letter-spacing:.04em;opacity:.92}
.hm-kpi-icon{font-size:1.25rem;background:rgba(255,255,255,.14);border-radius:10px;
  width:34px;height:34px;display:flex;align-items:center;justify-content:center}
.hm-kpi-val{font-size:1.85rem;font-weight:900;letter-spacing:-.01em;margin:8px 0 6px}
.hm-kpi-foot{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
.hm-kpi-pill{display:inline-flex;align-items:center;gap:4px;padding:2px 9px;
  border-radius:999px;font-size:.78rem;font-weight:800;background:rgba(0,0,0,.28)}
.hm-kpi-pill.good{color:#4ade80;border:1px solid rgba(74,222,128,.45)}
.hm-kpi-pill.bad{color:#fda4af;border:1px solid rgba(253,164,175,.45)}
.hm-kpi-pill.flat{color:#e2e8f0;border:1px solid rgba(226,232,240,.3)}
.hm-kpi-cnt{font-size:.74rem;opacity:.82}
</style>
"""


def record_card(r, meta):
    m = meta[r["label"]]
    arrow = "▼" if m["smaller"] else "▲"
    cls = "hm-team" if r["team"] else "hm-rec"
    badge = "<span class='hm-badge'>🏆 チーム最高記録</span>" if r["team"] else ""
    return (
        f"<div class='hm-card {cls}'>"
        f"<div class='hm-title'>自己ベスト更新{badge}</div>"
        f"<div class='hm-main'>{_short_name(r['player'])} が "
        f"「{_esc(r['label'])}」を更新しました！</div>"
        f"<div class='hm-sub'>{_fmt_val(r['new'], m['digits'], m['unit'])} "
        f"（これまで {_fmt_val(r['old'], m['digits'], m['unit'])} {arrow}）</div>"
        f"</div>"
    )


def streak_card(label, s, meta, hot=True):
    m = meta[label]
    cls = "hm-streak" if hot else "hm-king"
    head = f"🔥 {s['weeks']}週連続 1位！" if s["weeks"] >= 2 else "👑 今週の1位"
    return (
        f"<div class='hm-card {cls}'>"
        f"<div class='hm-title'>{_esc(label)}</div>"
        f"<div class='hm-main'>{_short_name(s['player'])}</div>"
        f"<div class='hm-sub'>{head} 週平均 "
        f"{_fmt_val(s['value'], m['digits'], m['unit'])}</div>"
        f"</div>"
    )


TICKER_CSS = """
<style>
@keyframes hm-scroll{from{transform:translateX(0)}to{transform:translateX(-50%)}}
@keyframes hm-pulse{0%,100%{opacity:1}50%{opacity:.55}}
@keyframes hm-slide{from{opacity:0;transform:translateY(-14px)}to{opacity:1;transform:none}}
.hm-ticker{display:flex;align-items:stretch;overflow:hidden;border-radius:10px;
  margin:6px 0 14px;background:linear-gradient(90deg,#050d24,#0b1f4d);
  border-top:3px solid #e11d2e;box-shadow:0 3px 14px rgba(0,0,0,.4);
  animation:hm-slide .7s ease-out}
.hm-ticker .hm-label{flex:none;display:flex;flex-direction:column;justify-content:center;
  padding:6px 18px 6px 14px;background:#e11d2e;color:#fff;font-weight:900;
  letter-spacing:.12em;font-size:1.25rem;line-height:1.1;
  clip-path:polygon(0 0,100% 0,calc(100% - 14px) 100%,0 100%);
  animation:hm-pulse 1.6s ease-in-out infinite}
.hm-ticker .hm-label small{font-size:.6rem;letter-spacing:.2em;font-weight:700;opacity:.9}
.hm-ticker .hm-viewport{flex:1;overflow:hidden;display:flex;align-items:center;
  mask-image:linear-gradient(90deg,transparent,#000 3%,#000 97%,transparent)}
.hm-ticker .hm-track{display:inline-flex;white-space:nowrap;
  animation:hm-scroll var(--hm-dur,40s) linear infinite}
.hm-ticker:hover .hm-track{animation-play-state:paused}
.hm-ticker .hm-item{color:#fff;font-size:1.05rem;font-weight:600;padding:10px 0}
.hm-ticker .hm-tag{display:inline-block;margin-right:8px;padding:1px 9px;border-radius:4px;
  background:#f5c518;color:#111;font-weight:800;font-size:.85rem}
.hm-ticker .hm-tag.team{background:#ff9800}
.hm-ticker .hm-tag.hot{background:#ff4d4d;color:#fff}
.hm-ticker .hm-sub2{opacity:.8;font-size:.9rem;margin-left:6px}
.hm-ticker .hm-sep{color:#e11d2e;padding:0 26px;font-size:1.1rem}
@media (prefers-reduced-motion:reduce){.hm-ticker .hm-track{animation:none}}
</style>
"""


def build_ticker(records, hot, meta, day_label):
    items = []
    for r in records[:HOME_TICKER_MAX]:
        m = meta[r["label"]]
        tag = (
            "<span class='hm-tag team'>🏆 チーム最高記録</span>"
            if r["team"]
            else "<span class='hm-tag'>自己ベスト更新</span>"
        )
        items.append(
            f"<span class='hm-item'>{tag}{_short_name(r['player'])} "
            f"【{_esc(r['label'])}】 {_fmt_val(r['new'], m['digits'], m['unit'])}"
            f"<span class='hm-sub2'>（{_esc(day_label)} ／ これまで "
            f"{_fmt_val(r['old'], m['digits'], m['unit'])}）</span></span>"
        )
    for label, s_ in hot[:5]:
        m = meta[label]
        items.append(
            f"<span class='hm-item'><span class='hm-tag hot'>🔥 {s_['weeks']}週連続1位</span>"
            f"{_short_name(s_['player'])} 【{_esc(label)}】"
            f"<span class='hm-sub2'>（週平均 "
            f"{_fmt_val(s_['value'], m['digits'], m['unit'])}）</span></span>"
        )
    if not items:
        return ""
    sep = "<span class='hm-sep'>◆</span>"
    line = sep.join(items) + sep
    dur = max(30, int(len(re.sub(r"<.*?>", "", line)) * 0.32))
    return (
        f"<div class='hm-ticker' style='--hm-dur:{dur}s'>"
        f"<div class='hm-label'>速報<small>BREAKING</small></div>"
        f"<div class='hm-viewport'><div class='hm-track'>{line}{line}</div></div></div>"
    )


def _pick_random_players(candidates, count, previous=None):
    if len(candidates) <= count:
        return list(candidates)
    prev_set = set(previous or [])
    picked = random.sample(candidates, count)
    for _ in range(8):
        picked = random.sample(candidates, count)
        if set(picked) != prev_set:
            return picked
    return picked


def render_home_photo_strip(active_players):
    """ホーム画面の最上部に、登録済み選手写真をランダムに並べて表示し、押すと個人分析へ遷移する。"""
    candidates = [p for p in active_players if _get_player_photo_url(p)]
    if not candidates:
        candidates = list(PLAYER_PHOTOS.keys())
    if not candidates:
        return
    count = min(6, len(candidates))

    current_strip = st.session_state.get("home_photo_strip")
    valid_strip = [
        p
        for p in (current_strip or [])
        if p in candidates and _get_player_photo_url(p)
    ]
    if len(valid_strip) < count or st.session_state.pop(
        "_shuffle_home_strip", False
    ):
        valid_strip = _pick_random_players(candidates, count, current_strip)
        st.session_state["home_photo_strip"] = valid_strip

    shown = [
        (p, _fetch_photo_data_uri(_get_player_photo_url(p)))
        for p in valid_strip[:count]
    ]
    shown = [(p, uri) for p, uri in shown if uri]
    if not shown:
        return

    with st.container(border=True):
        cols = st.columns(len(shown))
        for idx, (col, (p, uri)) in enumerate(zip(cols, shown)):
            with col:
                st.markdown(
                    f"<div class='hm-photo-tile'>"
                    f"<img src='{uri}' alt='{_esc(p)}' />"
                    f"<div class='hm-photo-label'>{_esc(p)}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                if st.button(
                    "個人分析へ",
                    key=f"home_photo_btn_{idx}",
                    use_container_width=True,
                ):
                    st.session_state["_pending_nav"] = ("👤 個人分析", p)
                    st.rerun()


def render_home_tab(db_df, model, is_admin=False):
    st.markdown(HOME_CSS + TICKER_CSS, unsafe_allow_html=True)
    active_players = (
        db_df["Player Name"].dropna().unique().tolist()
        if db_df is not None and not db_df.empty and "Player Name" in db_df.columns
        else []
    )
    render_home_photo_strip(active_players)
    st.markdown("<div class='hm-hero-title'>Home</div>", unsafe_allow_html=True)
    if db_df is None or db_df.empty:
        st.info("練習データがまだ登録されていません。")
        return
    tidy_all, meta = prepare_home_data(db_df, model)
    if tidy_all.empty or not meta:
        st.info("集計できる指標データがありません。")
        return
    latest_day = tidy_all["Day"].max()
    today_jst = datetime.datetime.now(JST).date()
    days_ago = (today_jst - latest_day.date()).days
    ago_txt = "本日" if days_ago <= 0 else f"{days_ago}日前"

    def _norm(x):
        return unicodedata.normalize("NFKC", str(x)).strip().upper()

    conds = sorted(tidy_all["cond"].unique().tolist())
    fixed_norm = {_norm(c) for c in HOME_FIXED_CONDS}
    default_conds = [c for c in conds if _norm(c) in fixed_norm]
    period, sel_conds, min_sw = (
        HOME_DEFAULT_PERIOD,
        default_conds,
        HOME_MIN_SWINGS_DEFAULT,
    )
    if is_admin:
        with st.expander("⚙️ 管理者設定（選手には表示されません）"):
            c1, c2, c3 = st.columns([2, 3, 2])
            with c1:
                period = st.selectbox(
                    "📅 集計期間",
                    ["直近7日", "直近30日", "全期間"],
                    index=["直近7日", "直近30日", "全期間"].index(HOME_DEFAULT_PERIOD),
                    key="home_period",
                )
            with c2:
                sel_conds = st.multiselect(
                    "打撃条件", conds, default=default_conds, key="home_conds"
                )
            with c3:
                min_sw = st.number_input(
                    "ランキング最低スイング数",
                    min_value=1,
                    max_value=200,
                    value=HOME_MIN_SWINGS_DEFAULT,
                    key="home_minsw",
                )
            st.caption(
                f"既定: {HOME_DEFAULT_PERIOD} ／ 打撃条件 {'・'.join(HOME_FIXED_CONDS)} ／ "
                f"最低{HOME_MIN_SWINGS_DEFAULT}スイング。データ内の打撃条件: {', '.join(conds)}"
            )
    tidy = tidy_all[tidy_all["cond"].isin(sel_conds)]
    if tidy.empty:
        st.warning(
            "対象の打撃条件（1BT・BP・SBT）のデータがありません。"
            + ("管理者設定で打撃条件を確認してください。" if is_admin else "")
        )
        return
    latest_day = tidy["Day"].max()
    n_days = {"直近7日": 7, "直近30日": 30, "全期間": None}[period]
    if n_days:
        cur = tidy[tidy["Day"] > latest_day - pd.Timedelta(days=n_days)]
        prv = tidy[
            (tidy["Day"] > latest_day - pd.Timedelta(days=2 * n_days))
            & (tidy["Day"] <= latest_day - pd.Timedelta(days=n_days))
        ]
    else:
        cur, prv = tidy, tidy.iloc[0:0]
    st.caption(
        f"最終データ日: {latest_day:%Y-%m-%d}（{ago_txt}） ／ "
        f"対象選手 {tidy['player'].nunique()}名 ・ {len(tidy)}スイング"
    )
    streaks = {}
    for label, m_ in meta.items():
        s_ = current_streak(weekly_leaders(tidy, label, m_["smaller"], int(min_sw)))
        if s_:
            streaks[label] = s_
    hot = [(l, s_) for l, s_ in streaks.items() if s_["weeks"] >= 2]
    hot.sort(key=lambda x: -x[1]["weeks"])
    hot_cards = [streak_card(l, s_, meta, True) for l, s_ in hot]
    latest_recs = find_records(tidy, meta, latest_day)
    days_ago = (today_jst - latest_day.date()).days
    day_label = "本日" if days_ago <= 0 else f"{latest_day:%m/%d}"
    ticker_html = build_ticker(latest_recs, hot, meta, day_label)
    if ticker_html:
        st.markdown(ticker_html, unsafe_allow_html=True)

    st.subheader("Team Average")
    st.caption(
        f"チーム値＝選手ごとの平均の平均（{period}）。バッジは直前同期間との比較です。"
    )
    kpi_labels = [l for l in HOME_KPI_LABELS if l in meta] or list(meta)[:4]
    cols = st.columns(len(kpi_labels))
    for col, label in zip(cols, kpi_labels):
        m = meta[label]
        now_v = team_value(cur, label)
        old_v = team_value(prv, label) if not prv.empty else np.nan
        icon, bg_grad, accent = HOME_KPI_STYLES.get(
            label, ("📊", "linear-gradient(145deg,#243b55,#0f172a)", "#60a5fa")
        )
        n_players = int(cur.dropna(subset=[label])["player"].nunique())
        if pd.notna(now_v) and pd.notna(old_v):
            diff = now_v - old_v
            is_good = (diff < 0) if m["smaller"] else (diff > 0)
            arrow = "▼" if diff < 0 else ("▲" if diff > 0 else "•")
            pill_cls = "good" if is_good else ("bad" if diff != 0 else "flat")
            pill_txt = f"{arrow} {diff:+.{m['digits']}f}"
        else:
            pill_cls = "flat"
            pill_txt = "比較なし"
        with col:
            st.markdown(
                f"<div class='hm-kpi-card' style='background:{bg_grad};border-top:4px solid {accent}'>"
                f"<div class='hm-kpi-top'>"
                f"<span class='hm-kpi-label'>{_esc(label)}</span>"
                f"<span class='hm-kpi-icon'>{icon}</span>"
                f"</div>"
                f"<div class='hm-kpi-val'>{_esc(_fmt_val(now_v, m['digits'], m['unit']))}</div>"
                f"<div class='hm-kpi-foot'>"
                f"<span class='hm-kpi-pill {pill_cls}'>{_esc(pill_txt)}</span>"
                f"<span class='hm-kpi-cnt'>{n_players}名集計</span>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

    st.subheader("Ranking")
    st.caption(
        f"集計期間: {period}（平均で順位付け・{int(min_sw)}スイング以上）。右端は更新するたびに入れ替わるランダム指標です。"
    )
    fixed = [
        l
        for l in HOME_FIXED_TOP3
        if l in meta or (l == UPPER_KEY and "_upper" in tidy.columns)
    ]
    pool = [l for l in meta if l not in HOME_FIXED_TOP3]
    if "home_random_labels" not in st.session_state:
        st.session_state["home_random_labels"] = random.sample(
            pool, min(HOME_RANDOM_COUNT, len(pool))
        )
    rand = [l for l in st.session_state["home_random_labels"] if l in meta]
    tcols = st.columns(max(1, len(fixed) + len(rand)))
    for col, label in zip(tcols, fixed + rand):
        rows, sub = top3_for(cur, label, meta, int(min_sw))
        with col:
            st.markdown(
                top3_card(label, sub, rows, label in rand), unsafe_allow_html=True
            )

    with st.expander("📋 全選手のランキング（指標を選んで見る）"):
        r1, r2 = st.columns([3, 2])
        with r1:
            rank_label = st.selectbox("指標", list(meta), key="home_rank_metric")
        with r2:
            rank_mode = st.radio(
                "順位の基準", ["平均", "ベスト"], horizontal=True, key="home_rank_mode"
            )
        m = meta[rank_label]
        tbl = player_table(cur, rank_label, m["smaller"], int(min_sw))
        if tbl.empty:
            st.info("この期間に基準スイング数を満たす選手がいません。")
        else:
            tbl = tbl.sort_values(rank_mode, ascending=m["smaller"]).reset_index(
                drop=True
            )
            tbl.insert(0, "順位", range(1, len(tbl) + 1))
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            top = tbl.head(10).iloc[::-1]
            fig = go.Figure(
                go.Bar(
                    x=top[rank_mode],
                    y=[
                        f"{medals.get(r, '')} {p}"
                        for r, p in zip(top["順位"], top["player"])
                    ],
                    orientation="h",
                    marker_color=[
                        "#f5a623" if r == 1 else "#4a90d9" for r in top["順位"]
                    ],
                    text=[_fmt_val(v, m["digits"]) for v in top[rank_mode]],
                    textposition="outside",
                )
            )
            fig.update_layout(
                height=max(280, 38 * len(top) + 60),
                margin=dict(l=10, r=40, t=10, b=10),
                xaxis=dict(showgrid=False, rangemode="tozero"),
            )
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            show = tbl.rename(columns={"player": "選手"})
            for c in ["平均", "ベスト"]:
                show[c] = show[c].map(lambda v: _fmt_val(v, m["digits"]))
            st.dataframe(show, hide_index=True, use_container_width=True)

    st.subheader("Topix")
    st.caption("週（月曜始まり）ごとの平均で1位を判定。データのある週だけを数えます。")
    if hot_cards:
        st.markdown("".join(hot_cards), unsafe_allow_html=True)
    rest = [(l, s) for l, s in streaks.items() if s["weeks"] < 2]
    if rest:
        with st.expander("その他の指標の現在の1位", expanded=not hot_cards):
            st.markdown(
                "".join(streak_card(l, s, meta, False) for l, s in rest),
                unsafe_allow_html=True,
            )
    if not streaks:
        st.info(
            "週ごとの1位を判定できるデータがまだ足りません（2名以上が基準スイング数を満たした週が必要です）。"
        )

    st.subheader("Transition")
    st.caption(
        "バットスピード・スイング時間・アッパースイング角度（理想範囲的中率）の週別推移です。"
    )
    tr_cols = st.columns(3)
    tr_specs = [
        ("バットスピード", "#FF4B4B", "km/h"),
        ("スイング時間", "#10B981", "秒"),
        ("アッパースイング角度", "#F59E0B", "%"),
    ]
    for col_ui, (tr_title, line_color, unit_lbl) in zip(tr_cols, tr_specs):
        with col_ui:
            st.markdown(f"**{tr_title}**")
            if tr_title == "アッパースイング角度":
                if "_upper" not in tidy.columns:
                    st.info("アッパースイング角度データがありません。")
                    continue
                tmp_u = tidy.assign(hit=upper_hit_series(tidy)).dropna(subset=["hit"])
                wk_u = (
                    tmp_u.groupby(["Week", "player"])["hit"]
                    .agg(["mean", "count"])
                    .reset_index()
                )
                wk_u = wk_u[wk_u["count"] >= int(min_sw)]
                if wk_u.empty:
                    st.info("推移を描けるデータがありません。")
                    continue
                trend_u = (
                    wk_u.groupby("Week")["mean"]
                    .agg(チーム平均="mean", トップ週平均="max")
                    .reset_index()
                )
                fig_u = go.Figure()
                fig_u.add_trace(
                    go.Scatter(
                        x=trend_u["Week"],
                        y=trend_u["トップ週平均"] * 100,
                        name="トップ(週平均)",
                        line=dict(color=line_color, width=3),
                        mode="lines+markers",
                    )
                )
                fig_u.add_trace(
                    go.Scatter(
                        x=trend_u["Week"],
                        y=trend_u["チーム平均"] * 100,
                        name="チーム平均",
                        line=dict(color="#60A5FA", width=2.5, dash="dot"),
                        mode="lines+markers",
                    )
                )
                fig_u.update_layout(
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                    hovermode="x unified",
                    yaxis=dict(ticksuffix="%", rangemode="tozero"),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                )
                st.plotly_chart(
                    fig_u,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key="home_tr_upper",
                )
            else:
                if tr_title not in meta:
                    st.info(f"{tr_title} のデータがありません。")
                    continue
                m_tr = meta[tr_title]
                wk = (
                    tidy.dropna(subset=[tr_title])
                    .groupby(["Week", "player"])[tr_title]
                    .agg(["mean", "count"])
                    .reset_index()
                )
                wk = wk[wk["count"] >= int(min_sw)]
                if wk.empty:
                    st.info("推移を描けるデータがありません。")
                    continue
                agg_best = "min" if m_tr["smaller"] else "max"
                trend = (
                    wk.groupby("Week")["mean"]
                    .agg(チーム平均="mean", トップ週平均=agg_best)
                    .reset_index()
                )
                fig_t = go.Figure()
                fig_t.add_trace(
                    go.Scatter(
                        x=trend["Week"],
                        y=trend["トップ週平均"],
                        name="トップ(週平均)",
                        line=dict(color=line_color, width=3),
                        mode="lines+markers",
                    )
                )
                fig_t.add_trace(
                    go.Scatter(
                        x=trend["Week"],
                        y=trend["チーム平均"],
                        name="チーム平均",
                        line=dict(color="#60A5FA", width=2.5, dash="dot"),
                        mode="lines+markers",
                    )
                )
                fig_t.update_layout(
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                    hovermode="x unified",
                    yaxis=dict(rangemode="tozero"),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                )
                st.plotly_chart(
                    fig_t,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=f"home_tr_{tr_title}",
                )


# =========================================================
# 👤 個人分析 ＞ 全項目一覧（改修版）
# =========================================================
OV_KEYWORDS = [
    "スコア",
    "速度",
    "角度",
    "効率",
    "パワー",
    "時間",
    "スピード",
    "飛距離",
    "G)",
    "度",
    "xwOBA",
    "xBA",
]
OV_EXCLUDED_METRICS = [
    "オンプレーンスコア",
    "体とバットの角度スコア",
    "体の回転による加速スコア",
]
OV_KEY_METRICS = [
    ("バットスピード", "バットスピード", False, 1, "km/h"),
    ("スイング時間", "スイング時間", True, 3, "秒"),
    ("アッパースイング度", "アッパースイング角度", None, 1, "°"),
]
OV_HEX_SPECS = [
    ("バットスピード", "バットスピード", "bat_speed"),
    ("スイング時間", "スイング時間", "swing_time"),
    ("アッパースイング度", "アッパースイング角度", "upper"),
    ("打球速度", "打球速度", "exit_velo"),
    ("打球角度", "打球角度", "launch_angle"),
    ("パワー", "パワー", "power"),
]
OV_DIGITS3 = ["時間", "手の最大スピード", "xwOBA", "xBA"]
OV_NO_BEST = ["角度", "方向", "アッパー"]
OV_COLOR_RULES = [
    "xwOBA",
    "xBA",
    "バット角度",
    "バットの角度",
    "打球方向",
    "飛距離",
    "打球角度",
    "打球速度",
    "手の最大スピード",
    "パワー",
    "体の回転によるバットの加速の大きさ",
    "バットスピード",
    "スイング時間",
]
OV_CSS = """
<style>
.ov-big{font-size:2.1rem;font-weight:800;line-height:1.15}
.ov-big small{font-size:.9rem;font-weight:600;opacity:.8;margin-left:4px}
.ov-up{color:#4ade80;font-weight:700}.ov-down{color:#ff8a80;font-weight:700}
.ov-tile{border-radius:12px;padding:12px 14px;margin:6px 0 4px;min-height:124px;line-height:1.35;
  box-shadow:0 2px 6px rgba(0,0,0,.2);background:linear-gradient(135deg,#243b55,#141e30);color:#fff;
  border:1px solid rgba(255,255,255,.12)}
.ov-tname{font-size:.78rem;opacity:.85;min-height:2.1em}
.ov-tval{font-size:1.55rem;font-weight:800}
.ov-tsub{font-size:.75rem;opacity:.92;margin-top:2px}
.ov-rank{display:inline-block;padding:1px 7px;border-radius:999px;
  background:rgba(0,0,0,.28);font-weight:700;margin-left:4px}
.ov-hex-banner{border-radius:14px;padding:14px 18px;margin:6px 0 12px;
  box-shadow:0 2px 10px rgba(0,0,0,.22);font-weight:700}
.ov-hex-red{background:#fff1f2;color:#991b1b;border:2px solid #ef4444}
.ov-hex-blue{background:#eff6ff;color:#1e3a8a;border:2px solid #3b82f6}
.ov-hex-white{background:#ffffff;color:#111827;border:2px solid #cbd5e1}
.ov-photo-card{border-radius:14px;padding:12px;background:linear-gradient(135deg,#1e293b,#0f172a);
  border:1px solid rgba(255,255,255,.16);box-shadow:0 4px 14px rgba(0,0,0,.3);text-align:center}
.ov-photo-card img{border-radius:12px;height:390px;width:100%;object-fit:cover;object-position:top;display:block}
.ov-photo-cap{margin-top:10px;color:#fff;font-weight:700;font-size:1rem}
.ov-photo-empty{height:390px;display:flex;align-items:center;justify-content:center;
  border-radius:12px;background:rgba(255,255,255,.06);color:#cbd5e1;font-size:.95rem}
.ov-detail-box{border-radius:12px;padding:10px 14px;margin:4px 0 14px;
  background:rgba(36,59,85,.35);border:1px solid rgba(255,255,255,.16)}
</style>
"""


def _ov_fmt(name):
    return 3 if any(k in name for k in OV_DIGITS3) else 1


def _is_pitch_speed(name):
    return "投球速度" in str(name)


def _is_excluded_ov_metric(name):
    s = str(name)
    return _is_pitch_speed(s) or any(ex in s for ex in OV_EXCLUDED_METRICS)


def _is_smaller_better(name):
    return "時間" in str(name)


@st.cache_data(show_spinner=False)
def prepare_overview_data(df, _model):
    """全指標を数値化した「スイング1行」のDFを作る（xwOBA/xBA込み、投球速度・不要スコア除外）。"""
    if df is None or df.empty:
        return pd.DataFrame(), []
    d = calculate_xwoba_xba_df(df.copy(), _model)
    player_col = "Player Name" if "Player Name" in d.columns else d.columns[-1]
    cond_col = (
        "スイング条件"
        if "スイング条件" in d.columns
        else ("スイング条件_str" if "スイング条件_str" in d.columns else None)
    )
    day_str = d["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    day = pd.to_datetime(day_str, errors="coerce")
    out = pd.DataFrame({"player": d[player_col].astype(str), "Day": day, "DayStr": day_str})
    out["cond"] = (
        d[cond_col].fillna("未設定").astype(str).str.strip() if cond_col else "未設定"
    )
    out["_zoneY"] = (
        pd.to_numeric(d["StrikeZoneY"], errors="coerce")
        if "StrikeZoneY" in d.columns
        else np.nan
    )
    bat_col = _resolve_col(d.columns, "バットスピード")
    metrics = []
    for c in d.columns:
        name = str(c)
        if _is_excluded_ov_metric(name):
            continue
        if not any(k in name for k in OV_KEYWORDS) or isinstance(d[c], pd.DataFrame):
            continue
        v = _to_num(d[c])
        if "手の最大スピード" in name and bat_col is not None:
            v = _to_num(d[bat_col]) / v
        v = v.replace([np.inf, -np.inf], np.nan)
        if v.dropna().empty:
            continue
        out[name] = v
        metrics.append(name)
    out = out.dropna(subset=["Day"])
    out = out[out["player"].notna() & (out["player"] != "nan")]
    return out, metrics


def _hit_rate_series(df, col):
    return upper_hit_series(pd.DataFrame({"_upper": df[col], "_zoneY": df["_zoneY"]}))


def _calc_percentile_rank(player_means_series, player, smaller=False):
    """チーム内の選手平均Seriesから、対象選手の「順位」と「上位◯%」を返す。"""
    s = player_means_series.dropna()
    if s.empty or player not in s.index:
        return None, None
    val = float(s.loc[player])
    n = len(s)
    rank = int((s < val).sum()) + 1 if smaller else int((s > val).sum()) + 1
    top_pct = (rank / n) * 100.0
    return rank, top_pct


def _score_value_by_color_rule(val, mode):
    """get_color の色付け基準に基づき、一番いい色を10点・一番ひどいラインを0点として線形換算する。"""
    if val is None or pd.isna(val):
        return 0.0
    v = float(val)
    if mode == "bat_speed":
        score = (v - 100.0) / (120.0 - 100.0) * 10.0
    elif mode == "swing_time":
        score = (0.17 - v) / (0.17 - 0.14) * 10.0
    elif mode == "upper":
        dist = abs(v - 15.0)
        score = (1.0 - dist / 15.0) * 10.0
    elif mode == "exit_velo":
        score = (v - 140.0) / (161.0 - 140.0) * 10.0
    elif mode == "launch_angle":
        dist = abs(v - 15.0)
        if dist <= 7.0:
            score = 10.0 - (dist / 7.0) * 5.0
        else:
            score = 5.0 - ((dist - 7.0) / 15.0) * 5.0
    elif mode == "power":
        score = (v - 3.0) / (4.5 - 3.0) * 10.0
    else:
        score = 5.0
    return round(float(np.clip(score, 0.0, 10.0)), 1)


def _render_hex_radar(cur_all, metrics, player):
    """全項目一覧の最上部に6角形能力図（左）と選手写真（右）を並べて描画。"""
    labels = []
    player_scores = []
    team_scores = []
    all_totals = {}

    players_in_period = cur_all["player"].dropna().unique().tolist()
    for p in players_in_period:
        all_totals[p] = 0.0

    for key, label, mode in OV_HEX_SPECS:
        col = _resolve_col(metrics, key)
        if col is None:
            p_means = pd.Series(dtype=float)
        else:
            p_means = cur_all.groupby("player")[col].mean()

        p_val = _score_value_by_color_rule(p_means.get(player, np.nan), mode)
        t_val = _score_value_by_color_rule(
            p_means.mean() if not p_means.empty else np.nan, mode
        )

        labels.append(label)
        player_scores.append(p_val)
        team_scores.append(t_val)

        for p in players_in_period:
            all_totals[p] += _score_value_by_color_rule(p_means.get(p, np.nan), mode)

    total_series = pd.Series(all_totals)
    q33 = float(total_series.quantile(0.33))
    q67 = float(total_series.quantile(0.67))
    my_total = float(total_series.get(player, 0.0))

    if my_total >= q67:
        tier_cls = "ov-hex-red"
        line_color = "#dc2626"
        fill_color = "rgba(220, 38, 38, 0.28)"
    elif my_total <= q33:
        tier_cls = "ov-hex-blue"
        line_color = "#2563eb"
        fill_color = "rgba(37, 99, 235, 0.28)"
    else:
        tier_cls = "ov-hex-white"
        line_color = "#f8fafc"
        fill_color = "rgba(248, 250, 252, 0.22)"

    col_radar, col_photo = st.columns([1.45, 1.0])

    with col_radar:
        st.markdown(
            f"<div class='ov-hex-banner {tier_cls}'>"
            f"🕸️ 6項目能力図（色基準 0〜10点評価） ／ 合計 <b>{my_total:.1f} / 60.0</b>"
            f"</div>",
            unsafe_allow_html=True,
        )

        theta = labels + [labels[0]]
        r_player = player_scores + [player_scores[0]]
        r_team = team_scores + [team_scores[0]]

        fig = go.Figure()
        fig.add_trace(
            go.Scatterpolar(
                r=r_team,
                theta=theta,
                name="チーム平均（薄線）",
                mode="lines+markers",
                line=dict(color="rgba(180, 190, 210, 0.55)", width=1.5, dash="dot"),
                marker=dict(size=5, color="rgba(180, 190, 210, 0.7)"),
                fill="toself",
                fillcolor="rgba(180, 190, 210, 0.08)",
            )
        )
        fig.add_trace(
            go.Scatterpolar(
                r=r_player,
                theta=theta,
                name=f"{player}（太線）",
                mode="lines+markers",
                line=dict(color=line_color, width=5),
                marker=dict(size=8, color=line_color),
                fill="toself",
                fillcolor=fill_color,
            )
        )
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True, range=[0, 10], tickvals=[0, 2, 4, 6, 8, 10]
                ),
                bgcolor="rgba(15, 23, 42, 0.35)",
            ),
            height=430,
            margin=dict(l=40, r=40, t=30, b=30),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5
            ),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with col_photo:
        photo_url = _get_player_photo_url(player)
        hand = PLAYER_HANDS.get(player, "-")
        uri = _fetch_photo_data_uri(photo_url) if photo_url else ""
        if uri:
            media_html = f"<img src='{uri}' alt='{_esc(player)}' />"
        else:
            media_html = "<div class='ov-photo-empty'>この選手の写真は未登録です</div>"
        st.markdown(
            f"<div class='ov-photo-card'>"
            f"{media_html}"
            f"<div class='ov-photo-cap'>{_esc(player)}（{hand}打）</div>"
            f"</div>",
            unsafe_allow_html=True,
        )


def _spark_measured_days(me_df, all_df, col, color="#4a90d9", height=155):
    """測定した日だけで構成する推移グラフ（未測定日を挟まず途切れない）。"""
    me_valid = me_df.dropna(subset=[col]).copy()
    if me_valid.empty:
        return None
    me_daily = me_valid.groupby("DayStr")[col].mean().sort_index()
    days = me_daily.index.tolist()
    team_by_day = (
        all_df[all_df["DayStr"].isin(days)]
        .dropna(subset=[col])
        .groupby(["DayStr", "player"])[col]
        .mean()
        .groupby("DayStr")
        .mean()
    )
    team_vals = [float(team_by_day.get(d, np.nan)) for d in days]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=days,
            y=team_vals,
            name="チーム平均",
            mode="lines+markers",
            connectgaps=True,
            line=dict(color="#999", width=2, dash="dot"),
            marker=dict(size=4, color="#999"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=days,
            y=me_daily.values,
            name="本人",
            mode="lines+markers",
            line=dict(color=color, width=3),
            marker=dict(size=6),
        )
    )
    fig.update_layout(
        height=height,
        margin=dict(l=5, r=5, t=5, b=5),
        showlegend=False,
        hovermode="x unified",
        xaxis=dict(type="category", showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(150,150,150,.2)"),
    )
    return fig


def render_player_overview(db_df, model, player):
    data, metrics = prepare_overview_data(db_df, model)
    if data.empty or not metrics:
        st.info("集計できる指標データがありません。")
        return
    st.markdown(HOME_CSS + OV_CSS, unsafe_allow_html=True)
    conds = sorted(data["cond"].unique().tolist())
    if "ov_conds" not in st.session_state:
        st.session_state["ov_conds"] = conds
    if "ov_period" not in st.session_state:
        st.session_state["ov_period"] = "直近30日"
    if "ov_open_metric" not in st.session_state:
        st.session_state["ov_open_metric"] = None

    pop_col, info_col = st.columns([1.4, 5.6])
    with pop_col:
        with st.popover("🎛️ 期間・打撃条件"):
            period = st.selectbox(
                "📅 期間",
                ["直近7日", "直近30日", "全期間"],
                index=["直近7日", "直近30日", "全期間"].index(
                    st.session_state["ov_period"]
                ),
                key="ov_period",
            )
            sel_conds = st.multiselect(
                "打撃条件",
                conds,
                default=[c for c in st.session_state["ov_conds"] if c in conds]
                or conds,
                key="ov_conds",
            )
    if not sel_conds:
        st.warning("打撃条件を1つ以上選択してください。")
        return
    base = data[data["cond"].isin(sel_conds)]
    if base.empty:
        st.warning("条件に一致するデータがありません。")
        return
    latest = base["Day"].max()
    n_days = {"直近7日": 7, "直近30日": 30, "全期間": None}[period]
    cur_all = (
        base
        if n_days is None
        else base[base["Day"] > latest - pd.Timedelta(days=n_days)]
    )
    me = cur_all[cur_all["player"] == player]
    if me.empty:
        st.warning(f"{player} の {period} のデータがありません。期間を広げてみてください。")
        return
    info_col.caption(
        f"**{player}** ／ 期間: **{period}**（〜{latest:%Y-%m-%d}） ／ "
        f"条件: {', '.join(sel_conds)} ／ {len(me)}スイング"
    )

    # 全項目一覧の最上部：六角形能力図（左）＋選手写真（右）
    _render_hex_radar(cur_all, metrics, player)

    player_means_df = cur_all.groupby("player")[metrics].mean()
    team_means = player_means_df.mean()
    st.subheader("⭐ 主要3項目")
    key_cols, key_used = st.columns(3), set()
    for col_ui, (key, label, smaller, digits, unit) in zip(key_cols, OV_KEY_METRICS):
        col = _resolve_col(metrics, key)
        with col_ui:
            if col is None or me[col].dropna().empty:
                st.info(f"{label} のデータがありません")
                continue
            key_used.add(col)
            vals = me[col].dropna()
            avg, n, t_avg = vals.mean(), len(vals), team_means[col]
            u = f"<small>{unit}</small>" if unit else ""
            if smaller is None:
                me_hit = _hit_rate_series(me, col)
                all_hit = _hit_rate_series(cur_all, col)
                hit = me_hit.mean()
                player_hit_means = all_hit.groupby(cur_all["player"]).mean()
                t_hit = player_hit_means.mean()
                rank, top_pct = _calc_percentile_rank(
                    player_hit_means, player, smaller=False
                )
                d = (hit - t_hit) * 100
                cls = "ov-up" if d >= 0 else "ov-down"
                rank_txt = (
                    f"<span class='ov-rank'>チーム内{rank}位・上位{top_pct:.0f}%</span>"
                    if rank is not None
                    else ""
                )
                sub1 = f"理想範囲への的中率 <b>{hit*100:.1f}%</b>"
                sub2 = (
                    f"チーム {t_hit*100:.1f}% {rank_txt} "
                    f"<span class='{cls}'>{'▲' if d >= 0 else '▼'} {d:+.1f}pt</span>"
                )
            else:
                best = vals.min() if smaller else vals.max()
                rank, top_pct = _calc_percentile_rank(
                    player_means_df[col], player, smaller=smaller
                )
                d = avg - t_avg
                good = (d < 0) if smaller else (d > 0)
                cls = "ov-up" if good else "ov-down"
                rank_txt = (
                    f"<span class='ov-rank'>チーム内{rank}位・上位{top_pct:.0f}%</span>"
                    if rank is not None
                    else ""
                )
                sub1 = (
                    f"{'最速' if smaller else '最高'} <b>{best:.{digits}f} {unit}</b> ／ {n}スイング"
                )
                sub2 = (
                    f"チーム平均 {t_avg:.{digits}f} {rank_txt} "
                    f"<span class='{cls}'>{'▲' if d > 0 else '▼'} {d:+.{digits}f}</span>"
                )
            st.markdown(
                f"<div class='hm-card hm-top'><div class='hm-title'>{_esc(label)}（平均）</div>"
                f"<div class='ov-big'>{avg:.{digits}f}{u}</div>"
                f"<div class='hm-sub'>{sub1}</div><div class='hm-sub'>{sub2}</div></div>",
                unsafe_allow_html=True,
            )
            fig_sp = _spark_measured_days(me, cur_all, col)
            if fig_sp is not None:
                st.plotly_chart(
                    fig_sp,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=f"ov_spark_{key}",
                )

    others = [
        m for m in metrics if m not in key_used and not _is_excluded_ov_metric(m)
    ]
    st.subheader("📋 その他の全項目")
    st.caption("項目ブロックを押すと下に推移グラフが開きます。もう一度押すと閉じます。")
    cols_per_row = 4
    for i in range(0, len(others), cols_per_row):
        row_items = others[i : i + cols_per_row]
        row = st.columns(cols_per_row)
        for ui, name in zip(row, row_items):
            vals = me[name].dropna()
            with ui:
                if vals.empty:
                    st.markdown(
                        f"<div class='ov-tile'><div class='ov-tname'>{_esc(name)}</div>"
                        f"<div class='ov-tsub'>データなし</div></div>",
                        unsafe_allow_html=True,
                    )
                    continue
                dg = _ov_fmt(name)
                avg, n = vals.mean(), len(vals)
                style = ""
                if any(k in name for k in OV_COLOR_RULES):
                    try:
                        bg, fg = get_color(avg, name, eff_val=avg)
                        style = f"style='background:{bg};color:{fg}'"
                    except Exception:
                        style = ""
                nb = any(k in name for k in OV_NO_BEST)
                smaller = _is_smaller_better(name)
                ext = (
                    f"範囲 {vals.min():.{dg}f} 〜 {vals.max():.{dg}f}"
                    if nb
                    else f"{'最速' if smaller else '最高'} {(vals.min() if smaller else vals.max()):.{dg}f}"
                )
                rank, top_pct = _calc_percentile_rank(
                    player_means_df[name], player, smaller=smaller
                )
                rank_txt = (
                    f"（上位{top_pct:.0f}%・{rank}位）" if rank is not None else ""
                )
                is_open = st.session_state["ov_open_metric"] == name
                st.markdown(
                    f"<div class='ov-tile' {style}><div class='ov-tname'>{_esc(name)}</div>"
                    f"<div class='ov-tval'>{avg:.{dg}f}</div><div class='ov-tsub'>{ext}</div>"
                    f"<div class='ov-tsub'>チーム平均 {team_means[name]:.{dg}f} {rank_txt} ／ {n}件</div></div>",
                    unsafe_allow_html=True,
                )
                btn_label = "▲ 推移グラフを閉じる" if is_open else "▼ 推移グラフを表示"
                if st.button(btn_label, key=f"ov_toggle_{name}", use_container_width=True):
                    st.session_state["ov_open_metric"] = None if is_open else name
                    st.rerun()

        open_in_row = [
            name for name in row_items if st.session_state["ov_open_metric"] == name
        ]
        if open_in_row:
            open_name = open_in_row[0]
            st.markdown(
                f"<div class='ov-detail-box'><b>📈 {_esc(open_name)} 推移グラフ（本人 vs チーム平均）</b></div>",
                unsafe_allow_html=True,
            )
            fig_detail = _spark_measured_days(
                me, cur_all, open_name, color="#f59e0b", height=250
            )
            if fig_detail is not None:
                st.plotly_chart(
                    fig_detail,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=f"ov_detail_chart_{open_name}",
                )
            else:
                st.info("推移グラフを表示できるデータがありません。")

    with st.expander("📑 表で見る（全項目）"):
        rows = []
        for name in [m for m in metrics if not _is_excluded_ov_metric(m)]:
            vals = me[name].dropna()
            if vals.empty:
                continue
            dg = _ov_fmt(name)
            nb = any(k in name for k in OV_NO_BEST)
            smaller = _is_smaller_better(name)
            best = np.nan if nb else (vals.min() if smaller else vals.max())
            rank, top_pct = _calc_percentile_rank(
                player_means_df[name], player, smaller=smaller
            )
            rows.append(
                {
                    "指標": name,
                    "平均": f"{vals.mean():.{dg}f}",
                    "ベスト": "-" if nb else f"{best:.{dg}f}",
                    "チーム平均": f"{team_means[name]:.{dg}f}",
                    "チーム内順位": f"{rank}位（上位{top_pct:.0f}%）"
                    if rank is not None
                    else "-",
                    "件数": len(vals),
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


# --- アプリケーション本体 ---
st.set_page_config(
    page_title="TOYOTA BASEBALL", layout="wide", initial_sidebar_state="collapsed"
)
if "ok" not in st.session_state:
    st.session_state["ok"] = False
if "password" not in st.session_state:
    st.session_state["password"] = ""
if not st.session_state["ok"]:
    st.title("⚾️ TOYOTA BASEBALL CLUB")
    val = st.text_input("PASSWORD", type="password")
    if st.button("LOGIN"):
        if val in ["1189", "3335", ADMIN_PW]:
            st.session_state["ok"] = True
            st.session_state["password"] = val
            st.rerun()
        else:
            st.error("パスワードが正しくありません")
else:
    knn_model = load_knn_model()
    current_pw = st.session_state["password"]
    db_practice = load_data_from_github(GITHUB_FILE_PATH)
    db_game = load_data_from_github(GITHUB_GAME_FILE_PATH)
    if current_pw == "3335":
        target_players = ["#33 網谷 圭将", "#35 永濱 晃汰"]
        if not db_practice.empty:
            player_col = (
                "Player Name" if "Player Name" in db_practice.columns else "選手名"
            )
            if player_col in db_practice.columns:
                db_practice = db_practice[db_practice[player_col].isin(target_players)]
        if not db_game.empty:
            player_col_game = (
                "Player Name" if "Player Name" in db_game.columns else "選手名"
            )
            if player_col_game in db_game.columns:
                db_game = db_game[db_game[player_col_game].isin(target_players)]
    db_df = db_practice.copy() if not db_practice.empty else pd.DataFrame()
    is_admin = current_pw == ADMIN_PW
    P_HOME, P_PERSONAL, P_COMPARE, P_REGISTER, P_GAME = (
        "🏠 ホーム",
        "👤 個人分析",
        "⚔️ 比較分析",
        "📝 データ登録",
        "🏟️ 試合分析",
    )
    PAGES = (
        [P_HOME, P_PERSONAL, P_COMPARE]
        + ([P_REGISTER] if is_admin else [])
        + [P_GAME]
    )

    existing_players_sb = []
    if not db_df.empty:
        player_col_sb = (
            "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
        )
        existing_players_sb = sort_players_by_number(
            db_df[player_col_sb].dropna().unique().tolist()
        )
    options_sb = ["-- 選手を選択してください --"] + existing_players_sb

    # ホーム写真クリック等による保留中の画面・選手遷移をウィジェット描画前に適用
    pending_nav = st.session_state.pop("_pending_nav", None)
    if pending_nav is not None:
        target_page, target_player = pending_nav
        if target_page in PAGES:
            st.session_state["nav_page"] = target_page
        if target_player:
            resolved_player = _resolve_player_option(
                target_player, existing_players_sb
            )
            st.session_state["_sel_player"] = resolved_player
            st.session_state["sidebar_personal_player"] = (
                resolved_player if resolved_player in options_sb else options_sb[0]
            )
        st.session_state["p_view"] = "全項目一覧"

    if (
        "nav_page" not in st.session_state
        or st.session_state["nav_page"] not in PAGES
    ):
        st.session_state["nav_page"] = P_HOME
    if (
        "sidebar_personal_player" not in st.session_state
        or st.session_state["sidebar_personal_player"] not in options_sb
    ):
        prev_sel = st.session_state.get("_sel_player")
        st.session_state["sidebar_personal_player"] = (
            prev_sel if prev_sel in options_sb else options_sb[0]
        )

    st.markdown(NAV_CSS, unsafe_allow_html=True)

    selected_player = None
    with st.sidebar:
        st.markdown("### ⚾️ TOYOTA BASEBALL")
        page = st.radio("メニュー", PAGES, key="nav_page", label_visibility="collapsed")
        if page == P_PERSONAL and not db_df.empty:
            chosen_sb = st.selectbox(
                "👤 分析する選手を選択",
                options_sb,
                key="sidebar_personal_player",
            )
            if chosen_sb != options_sb[0]:
                selected_player = chosen_sb
                st.session_state["_sel_player"] = chosen_sb
            else:
                st.session_state["_sel_player"] = None

    # ページが切り替わるたびにホーム上部のランダム選手を自動再抽選
    if st.session_state.get("_last_nav_page") != page:
        st.session_state["_last_nav_page"] = page
        st.session_state["_shuffle_home_strip"] = True

    # ---------------------------------------------------------
    # タブ0：ホーム
    # ---------------------------------------------------------
    if page == P_HOME:
        render_home_tab(db_df, knn_model, is_admin=is_admin)

    # ---------------------------------------------------------
    # タブ1：個人分析（選手選択はサイドバーで完結）
    # ---------------------------------------------------------
    if page == P_PERSONAL:
        st.title("🔵 個人別打撃分析")
        if db_df.empty:
            st.info("練習データがまだ登録されていません。")
        elif not selected_player:
            st.info("左上の「☰」メニューを開き、サイドバーから選手を選択してください。")
        else:
            player_col = (
                "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
            )
            p_view = st.radio(
                "表示", ["全項目一覧", "コース別分析"], horizontal=True, key="p_view"
            )
            if p_view == "全項目一覧":
                render_player_overview(db_df, knn_model, selected_player)
            if p_view == "コース別分析":
                cond_col = (
                    "スイング条件"
                    if "スイング条件" in db_df.columns
                    else "スイング条件_str"
                )
                db_df[cond_col] = (
                    db_df[cond_col].fillna("未設定").astype(str).str.strip()
                )
                all_possible_conds = sorted(db_df[cond_col].unique().tolist())
                pdf = db_df[db_df[player_col] == selected_player].copy()
                if not pdf.empty:
                    pdf = calculate_xwoba_xba_df(pdf, knn_model)
                    pdf["Date_Only_Str"] = (
                        pdf["DateTime"]
                        .astype(str)
                        .str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
                    )
                    pdf["Date_Only"] = pd.to_datetime(
                        pdf["Date_Only_Str"], errors="coerce"
                    ).dt.date
                    valid_dates = pdf["Date_Only"].dropna()
                    min_date = (
                        min(valid_dates)
                        if not valid_dates.empty
                        else datetime.date(2024, 1, 1)
                    )
                    max_date = (
                        max(valid_dates)
                        if not valid_dates.empty
                        else datetime.date.today()
                    )
                    c1, c2, c3 = st.columns([2, 3, 3])
                    with c1:
                        with st.popover("🎛️ 期間・打撃条件"):
                            date_range = st.date_input(
                                "分析期間",
                                value=(min_date, max_date),
                                key="range_tab1",
                            )
                            sel_conds = st.multiselect(
                                "打撃条件 (U列)",
                                all_possible_conds,
                                default=all_possible_conds,
                                key="cond_tab1",
                            )
                    with c2:
                        keywords = [
                            "スコア",
                            "速度",
                            "角度",
                            "効率",
                            "パワー",
                            "時間",
                            "スピード",
                            "飛距離",
                            "G)",
                            "度",
                            "xwOBA",
                            "xBA",
                        ]
                        valid_metrics = [
                            c
                            for c in pdf.columns
                            if any(k in str(c) for k in keywords)
                            and not _is_pitch_speed(c)
                        ]
                        valid_metrics = [
                            c
                            for c in valid_metrics
                            if pd.to_numeric(pdf[c], errors="coerce").dropna().any()
                        ]
                        priority = [
                            "xwOBA",
                            "xBA",
                            "バットスピード (km/h)",
                            "スイング時間 (秒)",
                            "アッパースイング度 (°)",
                        ]
                        sorted_metrics = [m for m in priority if m in valid_metrics] + [
                            m for m in valid_metrics if m not in priority
                        ]
                        target_metric = st.selectbox(
                            "分析指標", sorted_metrics, key="m_tab1"
                        )
                    with c3:
                        cond_txt = ", ".join(sel_conds) if sel_conds else "未選択"
                        rng_txt = (
                            f"{date_range[0]}〜{date_range[1]}"
                            if isinstance(date_range, (list, tuple))
                            and len(date_range) == 2
                            else "全期間"
                        )
                        st.caption(f"期間: {rng_txt} ／ 条件: {cond_txt}")
                    mask = pdf[cond_col].isin(sel_conds)
                    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
                        mask &= (pdf["Date_Only"] >= date_range[0]) & (
                            pdf["Date_Only"] <= date_range[1]
                        )
                    vdf = pdf[mask].copy()
                    if vdf.empty:
                        st.warning("⚠️ 一致するデータがありません。")
                    else:
                        if (
                            "手の最大スピード" in target_metric
                            and "バットスピード (km/h)" in vdf.columns
                        ):
                            vdf[target_metric] = pd.to_numeric(
                                vdf["バットスピード (km/h)"], errors="coerce"
                            ) / pd.to_numeric(vdf[target_metric], errors="coerce")
                        else:
                            vdf[target_metric] = pd.to_numeric(
                                vdf[target_metric], errors="coerce"
                            )
                        valid_vals = vdf[target_metric].dropna()
                        if not valid_vals.empty:
                            m_avg = valid_vals.mean()
                            is_time = "時間" in target_metric
                            m_best = valid_vals.min() if is_time else valid_vals.max()
                            label_best = "最速 (MIN)" if is_time else "最高 (MAX)"
                            fmt_str = (
                                ".3f"
                                if any(
                                    k in target_metric
                                    for k in ["時間", "手の最大スピード", "xwOBA", "xBA"]
                                )
                                else ".1f"
                            )
                            m_col1, m_col2, m_col3, m_col4 = st.columns([2, 2, 2, 3])
                            with m_col1:
                                st.metric(
                                    label=f"📊 {target_metric} (平均)",
                                    value=f"{m_avg:{fmt_str}}",
                                )
                            with m_col2:
                                st.metric(
                                    label=f"🔥 {target_metric} ({label_best})",
                                    value=f"{m_best:{fmt_str}}",
                                )
                            with m_col3:
                                st.metric(
                                    label="⚾️ 対象スイング数",
                                    value=f"{len(vdf)} 件",
                                )
                            with m_col4:
                                st.info(
                                    f"💡 選択中の指標: **{target_metric}**\n\n(分析期間・条件内の全 {len(vdf)} スイングを集計)"
                                )
                        st.subheader(f"📊 {target_metric}：ゾーン別詳細分析")
                        vdf["StrikeZoneX"] = pd.to_numeric(
                            vdf["StrikeZoneX"], errors="coerce"
                        )
                        vdf["StrikeZoneY"] = pd.to_numeric(
                            vdf["StrikeZoneY"], errors="coerce"
                        )
                        hand = PLAYER_HANDS.get(selected_player, "右")
                        fig_heat = go.Figure()
                        fig_heat.add_shape(
                            type="rect",
                            x0=-500,
                            x1=500,
                            y0=-100,
                            y1=600,
                            fillcolor="#1a4314",
                            line_width=0,
                            layer="below",
                        )
                        L_x, L_y, R_x, R_y = 125, 140, -125, 140
                        fig_heat.add_shape(
                            type="path",
                            path=f"M {R_x} {R_y} L -450 600 L 450 600 L {L_x} {L_y} Z",
                            fillcolor="#8B4513",
                            line_width=0,
                            layer="below",
                        )
                        fig_heat.add_shape(
                            type="circle",
                            x0=-120,
                            x1=120,
                            y0=-50,
                            y1=160,
                            fillcolor="#8B4513",
                            line_width=0,
                            layer="below",
                        )
                        fig_heat.add_shape(
                            type="path",
                            path="M -25 70 L 25 70 L 25 45 L 0 5 L -25 45 Z",
                            fillcolor="white",
                            line=dict(color="#444", width=3),
                            layer="below",
                        )
                        grid_side = 55
                        z_x_start, z_y_start = -(grid_side * 2.5), 180
                        grid_val = np.zeros((5, 5))
                        grid_count = np.zeros((5, 5))
                        grid_max = np.full((5, 5), -9999.0)
                        grid_min = np.full((5, 5), 9999.0)
                        for _, row in vdf.dropna(
                            subset=["StrikeZoneX", "StrikeZoneY", target_metric]
                        ).iterrows():
                            r = (
                                0
                                if row["StrikeZoneY"] > SZ_Y_MAX
                                else 1
                                if row["StrikeZoneY"] > SZ_Y_TH2
                                else 2
                                if row["StrikeZoneY"] > SZ_Y_TH1
                                else 3
                                if row["StrikeZoneY"] > SZ_Y_MIN
                                else 4
                            )
                            c = (
                                0
                                if row["StrikeZoneX"] < SZ_X_MIN
                                else 1
                                if row["StrikeZoneX"] < SZ_X_TH1
                                else 2
                                if row["StrikeZoneX"] <= SZ_X_TH2
                                else 3
                                if row["StrikeZoneX"] <= SZ_X_MAX
                                else 4
                            )
                            val = row[target_metric]
                            grid_val[r, c] += val
                            grid_count[r, c] += 1
                            if val > grid_max[r, c]:
                                grid_max[r, c] = val
                            if val < grid_min[r, c]:
                                grid_min[r, c] = val
                        display_grid = np.where(
                            grid_count > 0, grid_val / grid_count, 0
                        )
                        for r in range(5):
                            for c in range(5):
                                x0, x1 = (
                                    z_x_start + c * grid_side,
                                    z_x_start + (c + 1) * grid_side,
                                )
                                y0, y1 = (
                                    z_y_start + (4 - r) * grid_side,
                                    z_y_start + (5 - r) * grid_side,
                                )
                                val_h = display_grid[r, c]
                                color, f_color = get_color(
                                    val_h,
                                    target_metric,
                                    row_idx=max(0, min(2, r - 1)),
                                )
                                fig_heat.add_shape(
                                    type="rect",
                                    x0=x0,
                                    x1=x1,
                                    y0=y0,
                                    y1=y1,
                                    fillcolor=color,
                                    line=dict(color="#222", width=1),
                                )
                                if grid_count[r, c] > 0:
                                    v_max, v_min, v_cnt = (
                                        grid_max[r, c],
                                        grid_min[r, c],
                                        int(grid_count[r, c]),
                                    )
                                    fmt = (
                                        ".3f"
                                        if any(
                                            k in target_metric
                                            for k in [
                                                "時間",
                                                "手の最大スピード",
                                                "xwOBA",
                                                "xBA",
                                            ]
                                        )
                                        else ".1f"
                                    )
                                    fig_heat.add_annotation(
                                        x=(x0 + x1) / 2,
                                        y=(y0 + y1) / 2,
                                        text=f"{val_h:{fmt}}",
                                        showarrow=False,
                                        font=dict(
                                            size=14, color=f_color, weight="bold"
                                        ),
                                    )
                                    hover_label = (
                                        f"平均: {val_h:{fmt}}<br>最大: {v_max:{fmt}}<br>"
                                        f"最小: {v_min:{fmt}}<br>試行: {v_cnt}"
                                    )
                                    fig_heat.add_trace(
                                        go.Scatter(
                                            x=[(x0 + x1) / 2],
                                            y=[(y0 + y1) / 2],
                                            text=[hover_label],
                                            hoverinfo="text",
                                            mode="markers",
                                            marker=dict(
                                                color="rgba(0,0,0,0)", size=25
                                            ),
                                            showlegend=False,
                                        )
                                    )
                        fig_heat.add_shape(
                            type="rect",
                            x0=z_x_start + grid_side,
                            x1=z_x_start + 4 * grid_side,
                            y0=z_y_start + grid_side,
                            y1=z_y_start + 4 * grid_side,
                            line=dict(color="red", width=4),
                            layer="above",
                        )
                        fig_heat.update_layout(
                            width=900,
                            height=650,
                            xaxis=dict(range=[-320, 320], visible=False),
                            yaxis=dict(range=[-40, 520], visible=False),
                            margin=dict(l=0, r=0, t=10, b=0),
                        )
                        st.plotly_chart(fig_heat, use_container_width=True)
                        angle_col_name = next(
                            (
                                c
                                for c in [
                                    "打球角度",
                                    "LaunchAngle",
                                    "Launch Angle",
                                    "Angle",
                                    "Launch_Angle",
                                ]
                                if c in vdf.columns
                            ),
                            None,
                        )
                        speed_col_name = next(
                            (
                                c
                                for c in [
                                    "打球速度",
                                    "ExitVelocity",
                                    "Exit Speed",
                                    "Ball Speed",
                                    "Exit_Speed",
                                ]
                                if c in vdf.columns
                            ),
                            None,
                        )
                        if (
                            angle_col_name
                            and speed_col_name
                            and target_metric in vdf.columns
                        ):
                            st.subheader(
                                f"📐 打球角度 (3°刻み) × 打球速度 (10km/h刻み) 別 {target_metric} マップ"
                            )
                            ang_cleaned = pd.to_numeric(
                                vdf[angle_col_name]
                                .astype(str)
                                .str.replace("°", "")
                                .str.strip(),
                                errors="coerce",
                            )
                            spd_cleaned = pd.to_numeric(
                                vdf[speed_col_name]
                                .astype(str)
                                .str.replace("km/h", "", case=False)
                                .str.replace("kmh", "", case=False)
                                .str.strip(),
                                errors="coerce",
                            )
                            metric_cleaned = pd.to_numeric(
                                vdf[target_metric], errors="coerce"
                            )
                            angle_df = pd.DataFrame(
                                {
                                    "angle": ang_cleaned,
                                    "speed": spd_cleaned,
                                    "metric_val": metric_cleaned,
                                }
                            ).dropna()
                            angle_df = angle_df[
                                (angle_df["angle"] >= -51)
                                & (angle_df["angle"] <= 51)
                            ]
                            if not angle_df.empty:
                                bins_angle = np.arange(-51, 54, 3)
                                min_spd = int(
                                    np.floor(angle_df["speed"].min() / 10) * 10
                                )
                                max_spd = int(
                                    np.ceil(angle_df["speed"].max() / 10) * 10
                                )
                                if min_spd >= max_spd:
                                    max_spd = min_spd + 10
                                bins_speed = np.arange(
                                    max(30, min_spd),
                                    min(180, max_spd + 10),
                                    10,
                                )
                                angle_df["bin_ang"] = pd.cut(
                                    angle_df["angle"],
                                    bins=bins_angle,
                                    right=False,
                                )
                                angle_df["bin_spd"] = pd.cut(
                                    angle_df["speed"],
                                    bins=bins_speed,
                                    right=False,
                                )
                                grouped = (
                                    angle_df.groupby(
                                        ["bin_ang", "bin_spd"], observed=False
                                    )
                                    .agg(
                                        count=("metric_val", "count"),
                                        sum_val=("metric_val", "sum"),
                                        mean_val=("metric_val", "mean"),
                                    )
                                    .reset_index()
                                )
                                grouped_valid = grouped[grouped["count"] > 0].copy()
                                if not grouped_valid.empty:
                                    (
                                        r_list,
                                        base_list,
                                        theta_list,
                                        width_list,
                                        color_list,
                                        hover_text_list,
                                    ) = ([], [], [], [], [], [])
                                    text_r, text_theta, text_val = [], [], []
                                    fmt = (
                                        ".3f"
                                        if any(
                                            k in target_metric
                                            for k in [
                                                "時間",
                                                "手の最大スピード",
                                                "xwOBA",
                                                "xBA",
                                            ]
                                        )
                                        else ".1f"
                                    )
                                    for _, row in grouped_valid.iterrows():
                                        ang_b = row["bin_ang"]
                                        spd_b = row["bin_spd"]
                                        ang_start, ang_end = ang_b.left, ang_b.right
                                        ang_center = (ang_start + ang_end) / 2.0
                                        spd_start, spd_end = spd_b.left, spd_b.right
                                        r_list.append(spd_end - spd_start)
                                        base_list.append(spd_start)
                                        theta_list.append(ang_center)
                                        width_list.append(ang_end - ang_start)
                                        m_val = row["mean_val"]
                                        color_list.append(m_val)
                                        hover_text_list.append(
                                            f"角度: {ang_start}° 〜 {ang_end}°<br>"
                                            f"速度: {spd_start} 〜 {spd_end} km/h<br>"
                                            f"打球数: {row['count']}球<br>"
                                            f"平均{target_metric}: {m_val:{fmt}}"
                                        )
                                        text_r.append((spd_start + spd_end) / 2.0)
                                        text_theta.append(ang_center)
                                        val_str = f"{m_val:{fmt}}"
                                        if (
                                            "xwOBA" in target_metric
                                            or "xBA" in target_metric
                                        ):
                                            val_str = val_str.replace("0.", ".")
                                        text_val.append(val_str)
                                    is_time = "時間" in target_metric
                                    colorscale = "YlOrRd_r" if is_time else "YlOrRd"
                                    if "xBA" in target_metric:
                                        cmin_val, cmax_val = 0.0, 0.6
                                    elif "xwOBA" in target_metric:
                                        cmin_val, cmax_val = 0.0, 0.8
                                    else:
                                        cmin_val = float(
                                            grouped_valid["mean_val"].min()
                                        )
                                        cmax_val = float(
                                            grouped_valid["mean_val"].max()
                                        )
                                        if cmin_val == cmax_val:
                                            cmin_val -= 1.0
                                            cmax_val += 1.0
                                    fig_angle = go.Figure()
                                    fig_angle.add_trace(
                                        go.Barpolar(
                                            r=r_list,
                                            base=base_list,
                                            theta=theta_list,
                                            width=width_list,
                                            marker_color=color_list,
                                            marker_colorscale=colorscale,
                                            marker_cmin=cmin_val,
                                            marker_cmax=cmax_val,
                                            marker_colorbar=dict(
                                                title=dict(
                                                    text=f"平均{target_metric}",
                                                    font=dict(
                                                        size=14, color="black"
                                                    ),
                                                ),
                                                thickness=20,
                                                len=0.8,
                                                tickfont=dict(
                                                    size=13, color="black"
                                                ),
                                            ),
                                            marker_line_color="white",
                                            marker_line_width=1.0,
                                            hoverinfo="text",
                                            hovertext=hover_text_list,
                                            name="Block",
                                        )
                                    )
                                    fig_angle.add_trace(
                                        go.Scatterpolar(
                                            r=text_r,
                                            theta=text_theta,
                                            mode="text",
                                            text=text_val,
                                            textfont=dict(
                                                size=14,
                                                color="black",
                                                weight="bold",
                                            ),
                                            hoverinfo="skip",
                                            showlegend=False,
                                        )
                                    )
                                    fig_angle.update_layout(
                                        polar=dict(
                                            sector=[-51, 51],
                                            radialaxis=dict(
                                                visible=True,
                                                showticklabels=True,
                                                ticks="outside",
                                                tickfont=dict(
                                                    size=14, color="black"
                                                ),
                                                title=dict(
                                                    text="打球速度 (km/h)",
                                                    font=dict(
                                                        size=15, color="black"
                                                    ),
                                                ),
                                                angle=90,
                                            ),
                                            angularaxis=dict(
                                                direction="counterclockwise",
                                                period=360,
                                                tickmode="array",
                                                tickvals=list(range(-50, 51, 10)),
                                                ticktext=[
                                                    f"{a}°"
                                                    for a in range(-50, 51, 10)
                                                ],
                                                tickfont=dict(
                                                    size=15, color="black"
                                                ),
                                            ),
                                        ),
                                        margin=dict(l=50, r=50, t=50, b=50),
                                        height=950,
                                        showlegend=False,
                                    )
                                    st.plotly_chart(
                                        fig_angle, use_container_width=True
                                    )
                        st.subheader(f"📍 {target_metric}：インパクトポイント")
                        fig_point = go.Figure()
                        fig_point.add_shape(
                            type="rect",
                            x0=-250,
                            x1=250,
                            y0=-50,
                            y1=300,
                            fillcolor="#8B4513",
                            line_width=0,
                            layer="below",
                        )
                        fig_point.add_shape(
                            type="path",
                            path="M -30 15 L 30 15 L 30 8 L 0 0 L -30 8 Z",
                            fillcolor="white",
                            line=dict(color="#444", width=2),
                        )
                        bx = 75 if hand == "左" else -75
                        fig_point.add_shape(
                            type="rect",
                            x0=bx - 15,
                            x1=bx + 15,
                            y0=20,
                            y1=160,
                            fillcolor="rgba(200,200,200,0.4)",
                            line_width=0,
                        )
                        fig_point.add_shape(
                            type="circle",
                            x0=bx - 10,
                            x1=bx + 10,
                            y0=165,
                            y1=195,
                            fillcolor="rgba(200,200,200,0.4)",
                            line_width=0,
                        )
                        fig_point.add_shape(
                            type="rect",
                            x0=SZ_X_MIN,
                            x1=SZ_X_MAX,
                            y0=SZ_Y_MIN,
                            y1=SZ_Y_MAX,
                            line=dict(color="rgba(255,255,255,0.8)", width=4),
                        )
                        for _, row in vdf.dropna(
                            subset=["StrikeZoneX", "StrikeZoneY", target_metric]
                        ).iterrows():
                            plot_x = row["StrikeZoneX"]
                            r_pt = (
                                0
                                if row["StrikeZoneY"] > SZ_Y_TH2
                                else 1
                                if row["StrikeZoneY"] > SZ_Y_TH1
                                else 2
                            )
                            dot_color, _ = get_color(
                                row[target_metric], target_metric, row_idx=r_pt
                            )
                            fig_point.add_trace(
                                go.Scatter(
                                    x=[plot_x],
                                    y=[row["StrikeZoneY"]],
                                    mode="markers",
                                    marker=dict(
                                        size=14,
                                        color=dot_color,
                                        line=dict(width=1.2, color="white"),
                                    ),
                                    showlegend=False,
                                )
                            )
                        fig_point.update_layout(
                            height=750,
                            xaxis=dict(range=[-130, 130], visible=False),
                            yaxis=dict(range=[-20, 230], visible=False),
                            margin=dict(l=0, r=0, t=10, b=0),
                        )
                        st.plotly_chart(fig_point, use_container_width=True)
                        st.subheader(f"📈 {target_metric}：月別推移")
                        pdf_for_graph = pdf.copy()
                        if (
                            "手の最大スピード" in target_metric
                            and "バットスピード (km/h)" in pdf_for_graph.columns
                        ):
                            pdf_for_graph[target_metric] = pd.to_numeric(
                                pdf_for_graph["バットスピード (km/h)"],
                                errors="coerce",
                            ) / pd.to_numeric(
                                pdf_for_graph[target_metric], errors="coerce"
                            )
                        else:
                            pdf_for_graph[target_metric] = pd.to_numeric(
                                pdf_for_graph[target_metric], errors="coerce"
                            )
                        pdf_for_graph["Month_Name"] = (
                            pd.to_datetime(pdf_for_graph["Date_Only"])
                            .dt.month.astype(str)
                            + "月"
                        )
                        pdf_for_graph["Month_Sort"] = pd.to_datetime(
                            pdf_for_graph["Date_Only"]
                        ).dt.strftime("%Y-%m")
                        graph_df = pdf_for_graph[
                            pdf_for_graph[cond_col].isin(sel_conds)
                        ].dropna(subset=[target_metric])
                        if not graph_df.empty:
                            monthly_stats = (
                                graph_df.groupby(["Month_Sort", "Month_Name"])[
                                    target_metric
                                ]
                                .agg(["mean", "max", "min"])
                                .reset_index()
                                .sort_values("Month_Sort")
                            )
                            fig_trend = go.Figure()
                            is_time = "時間" in target_metric
                            trend_best_label = (
                                "月間最速(MIN)" if is_time else "月間最大(MAX)"
                            )
                            trend_best_val = (
                                monthly_stats["min"]
                                if is_time
                                else monthly_stats["max"]
                            )
                            fig_trend.add_trace(
                                go.Scatter(
                                    x=monthly_stats["Month_Name"],
                                    y=trend_best_val,
                                    name=trend_best_label,
                                    line=dict(color="#FF4B4B", width=4),
                                    mode="lines+markers",
                                )
                            )
                            fig_trend.add_trace(
                                go.Scatter(
                                    x=monthly_stats["Month_Name"],
                                    y=monthly_stats["mean"],
                                    name="月間平均",
                                    line=dict(
                                        color="#0068C9", width=3, dash="dot"
                                    ),
                                    mode="lines+markers",
                                )
                            )
                            fig_trend.update_layout(
                                height=350,
                                margin=dict(l=20, r=20, t=20, b=20),
                                hovermode="x unified",
                                legend=dict(
                                    orientation="h",
                                    yanchor="bottom",
                                    y=1.02,
                                    xanchor="right",
                                    x=1,
                                ),
                                yaxis=dict(rangemode="tozero"),
                                xaxis=dict(type="category"),
                            )
                            st.plotly_chart(fig_trend, use_container_width=True)

    # ---------------------------------------------------------
    # タブ2：比較分析
    # ---------------------------------------------------------
    if page == P_COMPARE:
        st.title("⚔️ 選手間比較分析")
        if not db_df.empty:
            player_col = (
                "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
            )
            existing_players = sort_players_by_number(
                db_df[player_col].dropna().unique().tolist()
            )
            keywords = [
                "スコア",
                "速度",
                "角度",
                "効率",
                "パワー",
                "時間",
                "スピード",
                "飛距離",
                "G)",
                "度",
            ]
            all_metrics_c = [
                c for c in db_df.columns if any(k in str(c) for k in keywords)
            ]
            all_metrics_c = [
                c
                for c in all_metrics_c
                if pd.to_numeric(db_df[c], errors="coerce").dropna().any()
            ]
            priority = [
                "バットスピード (km/h)",
                "スイング時間 (秒)",
                "アッパースイング度 (°)",
            ]
            sorted_comp_metrics = [m for m in priority if m in all_metrics_c] + [
                m for m in all_metrics_c if m not in priority
            ]
            c1, c2 = st.columns(2)
            with c1:
                comp_metric = st.selectbox(
                    "比較指標", sorted_comp_metrics, key="m_tab2"
                )
            with c2:
                cond_col = (
                    "スイング条件"
                    if "スイング条件" in db_df.columns
                    else "スイング条件_str"
                )
                all_conds_c = sorted(
                    [str(x) for x in db_df[cond_col].unique().tolist()]
                )
                sel_conds_c = st.multiselect(
                    "打撃条件で絞り込む",
                    all_conds_c,
                    default=all_conds_c,
                    key="cond_tab2",
                )
            db_df_c = db_df.copy()
            db_df_c[cond_col] = (
                db_df_c[cond_col].fillna("未設定").astype(str).str.strip()
            )
            fdf = db_df_c[db_df_c[cond_col].isin(sel_conds_c)].copy()
            if not fdf.empty and comp_metric:
                if "手の最大スピード" in comp_metric:
                    fdf[comp_metric] = pd.to_numeric(
                        fdf["バットスピード (km/h)"], errors="coerce"
                    ) / pd.to_numeric(fdf[comp_metric], errors="coerce")
                else:
                    fdf[comp_metric] = pd.to_numeric(
                        fdf[comp_metric], errors="coerce"
                    )
                fdf["StrikeZoneY"] = pd.to_numeric(
                    fdf["StrikeZoneY"], errors="coerce"
                )
                is_time = "スイング時間" in comp_metric
                is_upper = "アッパースイング度" in comp_metric
                st.subheader(
                    f"🥇 {'理想範囲への的中率' if is_upper else '指標別'} トップ3"
                )
                if is_upper:

                    def check_success(row):
                        val, y = row[comp_metric], row["StrikeZoneY"]
                        if pd.isna(val) or pd.isna(y):
                            return None
                        if y > SZ_Y_TH2:
                            return 3.0 <= val <= 10.0
                        elif y > SZ_Y_TH1:
                            return 8.0 <= val <= 15.0
                        else:
                            return 10.0 <= val <= 20.0

                    fdf["is_success"] = fdf.apply(check_success, axis=1)
                    top3_series = (
                        fdf.groupby(player_col)["is_success"]
                        .mean()
                        .sort_values(ascending=False)
                        .head(3)
                    )
                    top3_scores = [f"{s*100:.1f}%" for s in top3_series.values]
                else:
                    top3_series = (
                        fdf.groupby(player_col)[comp_metric]
                        .mean()
                        .sort_values(ascending=is_time)
                        .head(3)
                    )
                    top3_scores = [
                        f"{s:.2f}"
                        if "手の最大スピード" in comp_metric
                        else (f"{s:.3f}" if is_time else f"{s:.1f}")
                        for s in top3_series.values
                    ]
                top3_names = top3_series.index.tolist()
                podium_order = (
                    [1, 0, 2]
                    if len(top3_names) >= 3
                    else list(range(len(top3_names)))
                )
                t_cols = st.columns(3)
                for i, idx in enumerate(podium_order):
                    if idx < len(top3_names):
                        name, score_str, rank = (
                            top3_names[idx],
                            top3_scores[idx],
                            idx + 1,
                        )
                        with t_cols[i]:
                            st.markdown(
                                "<div style='text-align: center; background-color: #333;"
                                " padding: 5px; border-radius: 5px;'><span style='font-size:"
                                " 1.1rem; font-weight: bold; color: white;'>"
                                f"{rank}位: {name}</span><br><span style='font-size: 0.9rem;"
                                f" color: #ddd;'>{score_str}</span></div>",
                                unsafe_allow_html=True,
                            )
                            grid, _ = get_3x3_grid(
                                fdf[fdf[player_col] == name], comp_metric
                            )
                            fig = go.Figure()
                            for r_idx in range(3):
                                for c_idx in range(3):
                                    v = grid[r_idx, c_idx]
                                    color, f_color = get_color(
                                        v, comp_metric, row_idx=r_idx
                                    )
                                    fig.add_shape(
                                        type="rect",
                                        x0=c_idx - 0.5,
                                        x1=c_idx + 0.5,
                                        y0=2.5 - r_idx,
                                        y1=1.5 - r_idx,
                                        fillcolor=color,
                                        line=dict(color="#222", width=2),
                                    )
                                    if v > 0:
                                        fig.add_annotation(
                                            x=c_idx,
                                            y=2 - r_idx,
                                            text=(
                                                f"{v:.2f}"
                                                if "手の最大スピード" in comp_metric
                                                else (
                                                    f"{v:.3f}" if is_time else f"{v:.1f}"
                                                )
                                            ),
                                            showarrow=False,
                                            font=dict(
                                                color=f_color,
                                                weight="bold",
                                                size=14,
                                            ),
                                        )
                            fig.update_layout(
                                height=350,
                                margin=dict(l=5, r=5, t=5, b=5),
                                xaxis=dict(visible=False, range=[-0.6, 2.6]),
                                yaxis=dict(visible=False, range=[-0.6, 2.6]),
                                plot_bgcolor="rgba(0,0,0,0)",
                                paper_bgcolor="rgba(0,0,0,0)",
                                showlegend=False,
                            )
                            st.plotly_chart(
                                fig,
                                use_container_width=True,
                                key=f"top3_{rank}",
                                config={"displayModeBar": False},
                            )
                st.markdown("---")
                st.subheader("🆚 2名ピックアップ比較")
                ca, cb = st.columns(2)
                with ca:
                    player_a = st.selectbox(
                        "選手Aを選択", existing_players, key="compare_a"
                    )
                with cb:
                    player_b = st.selectbox(
                        "選手Bを選択", existing_players, key="compare_b"
                    )
                if player_a and player_b:
                    limit = (
                        0.05
                        if "手の最大スピード" in comp_metric
                        else (0.010 if is_time else 5.0)
                    )
                    g_a, _ = get_3x3_grid(
                        fdf[fdf[player_col] == player_a], comp_metric
                    )
                    g_b, _ = get_3x3_grid(
                        fdf[fdf[player_col] == player_b], comp_metric
                    )
                    p_cols = st.columns(2)
                    for idx, (name, mine, yours) in enumerate(
                        [(player_a, g_a, g_b), (player_b, g_b, g_a)]
                    ):
                        with p_cols[idx]:
                            st.write(f"**{name} の傾向**")
                            fig_pair = go.Figure()
                            for r_idx in range(3):
                                for c_idx in range(3):
                                    v, ov = mine[r_idx, c_idx], yours[r_idx, c_idx]
                                    diff = abs(v - ov) if (v > 0 and ov > 0) else 0
                                    lw, lc = (
                                        (5, "yellow")
                                        if diff >= limit
                                        else (1, "gray")
                                    )
                                    if is_time:
                                        font_c = (
                                            "red"
                                            if (v < ov and v > 0 and ov > 0)
                                            else "blue"
                                            if (v > ov and v > 0 and ov > 0)
                                            else "black"
                                        )
                                    else:
                                        font_c = (
                                            "red"
                                            if (v > ov and v > 0 and ov > 0)
                                            else "blue"
                                            if (v < ov and v > 0 and ov > 0)
                                            else "black"
                                        )
                                    fig_pair.add_shape(
                                        type="rect",
                                        x0=c_idx - 0.5,
                                        x1=c_idx + 0.5,
                                        y0=2.5 - r_idx,
                                        y1=1.5 - r_idx,
                                        fillcolor="white",
                                        line=dict(color=lc, width=lw),
                                    )
                                    if v > 0:
                                        fig_pair.add_annotation(
                                            x=c_idx,
                                            y=2 - r_idx,
                                            text=(
                                                f"{v:.2f}"
                                                if "手の最大スピード" in comp_metric
                                                else (
                                                    f"{v:.3f}" if is_time else f"{v:.1f}"
                                                )
                                            ),
                                            showarrow=False,
                                            font=dict(
                                                color=font_c,
                                                weight="bold",
                                                size=16,
                                            ),
                                        )
                            fig_pair.update_layout(
                                height=400,
                                margin=dict(t=30),
                                xaxis=dict(
                                    tickvals=[0, 1, 2],
                                    ticktext=["左", "中", "右"],
                                    side="top",
                                ),
                                yaxis=dict(
                                    tickvals=[0, 1, 2], ticktext=["高", "中", "低"]
                                ),
                            )
                            st.plotly_chart(
                                fig_pair,
                                use_container_width=True,
                                key=f"pair_{idx}",
                            )

    # ---------------------------------------------------------
    # タブ3：データ登録
    # ---------------------------------------------------------
    if page == P_REGISTER:
        st.title("📝 データ登録")
        sub_tab_practice, sub_tab_game = st.tabs(
            ["🏋️ 練習データ登録", "🏟️ 試合データ登録"]
        )
        reg_players_sorted = sort_players_by_number(PLAYERS)
        with sub_tab_practice:
            c1, c2 = st.columns(2)
            with c1:
                p_reg_player = st.selectbox(
                    "登録する選手を選択",
                    reg_players_sorted,
                    key="reg_p_practice",
                )
            with c2:
                p_reg_date = st.date_input(
                    "打撃日を選択",
                    value=datetime.date.today(),
                    key="reg_d_practice",
                )
            p_uploaded_file = st.file_uploader(
                "練習のExcelファイルをアップロード (.xlsx)",
                type=["xlsx"],
                key="file_practice",
            )
            if p_uploaded_file is not None:
                try:
                    input_df = pd.read_excel(p_uploaded_file)
                    input_df["試合区別"] = "練習"
                    if st.button("練習データをGitHubへ保存"):
                        with st.spinner("保存中..."):
                            time_col_name = input_df.columns[0]
                            cmap = {
                                time_col_name: "time_col",
                                "ExitVelocity": "打球速度",
                                "PitchBallVelocity": "投球速度",
                                "LaunchAngle": "打球角度",
                                "ExitDirection": "打球方向",
                                "Spin": "回転数",
                                "Distance": "飛距離",
                                "SpinDirection": "回転方向",
                            }
                            input_df = input_df.rename(columns=cmap)
                            date_str = p_reg_date.strftime("%Y-%m-%d")
                            input_df["DateTime"] = (
                                date_str
                                + " "
                                + input_df["time_col"].astype(str).str.strip()
                            )
                            input_df["Player Name"] = p_reg_player
                            if "スイング条件" not in input_df.columns:
                                input_df["スイング条件"] = "未設定"
                            latest_db = load_data_from_github(GITHUB_FILE_PATH)
                            updated_db = (
                                pd.concat([latest_db, input_df], ignore_index=True)
                                if not latest_db.empty
                                else input_df
                            )
                            success, message = save_to_github(
                                updated_db, GITHUB_FILE_PATH
                            )
                            if success:
                                st.success("✅ 練習データを保存しました！")
                                st.balloons()
                            else:
                                st.error(f"❌ 失敗: {message}")
                except Exception as e:
                    st.error(f"❌ エラー: {e}")
        with sub_tab_game:
            c1, c2, c3 = st.columns(3)
            with c1:
                g_reg_player = st.selectbox(
                    "登録する選手を選択", reg_players_sorted, key="reg_p_game"
                )
            with c2:
                g_reg_date = st.date_input(
                    "打撃日を選択",
                    value=datetime.date.today(),
                    key="reg_d_game",
                )
            with c3:
                game_category = st.selectbox(
                    "試合区別",
                    [
                        "オープン戦",
                        "紅白戦",
                        "JAVA大会",
                        "二大大会",
                        "二大大会予選",
                        "その他",
                    ],
                    key="reg_cat_game",
                )
            g_uploaded_file = st.file_uploader(
                "試合のExcelファイルをアップロード (.xlsx)",
                type=["xlsx"],
                key="file_game",
            )
            if g_uploaded_file is not None:
                try:
                    input_df = pd.read_excel(g_uploaded_file)
                    input_df["試合区別"] = game_category
                    if "コース" in input_df.columns:
                        coords = input_df["コース"].apply(convert_course_to_coord)
                        input_df["StrikeZoneX"] = [c[0] for c in coords]
                        input_df["StrikeZoneY"] = [c[1] for c in coords]
                    if st.button("試合データをGitHubへ保存"):
                        with st.spinner("保存中..."):
                            time_col_name = input_df.columns[0]
                            cmap = {
                                time_col_name: "time_col",
                                "ExitVelocity": "打球速度",
                                "PitchBallVelocity": "投球速度",
                                "LaunchAngle": "打球角度",
                                "ExitDirection": "打球方向",
                                "Spin": "回転数",
                                "Distance": "飛距離",
                                "SpinDirection": "回転方向",
                            }
                            input_df = input_df.rename(columns=cmap)
                            date_str = g_reg_date.strftime("%Y-%m-%d")
                            input_df["DateTime"] = (
                                date_str
                                + " "
                                + input_df["time_col"].astype(str).str.strip()
                            )
                            input_df["Player Name"] = g_reg_player
                            if "スイング条件" not in input_df.columns:
                                input_df["スイング条件"] = "未設定"
                            latest_db = load_data_from_github(GITHUB_GAME_FILE_PATH)
                            updated_db = (
                                pd.concat([latest_db, input_df], ignore_index=True)
                                if not latest_db.empty
                                else input_df
                            )
                            success, message = save_to_github(
                                updated_db, GITHUB_GAME_FILE_PATH
                            )
                            if success:
                                st.success(
                                    f"✅ [{game_category}] データを保存しました！"
                                )
                                st.balloons()
                            else:
                                st.error(f"❌ 失敗: {message}")
                except Exception as e:
                    st.error(f"❌ エラー: {e}")

    # ---------------------------------------------------------
    # タブ4：試合分析
    # ---------------------------------------------------------
    if page == P_GAME:
        st.title("🏟️ 試合分析")
        if not db_game.empty:
            game_player_col = (
                "Player Name"
                if "Player Name" in db_game.columns
                else db_game.columns[-1]
            )
            game_players = sort_players_by_number(
                db_game[game_player_col].dropna().unique().tolist()
            )
            c1, c2, c3 = st.columns([2, 3, 3])
            with c1:
                target_game_player = st.selectbox(
                    "分析する選手を選択", game_players, key="p_tab4"
                )
            player_hand = PLAYER_HANDS.get(target_game_player, "右")
            st.markdown(
                f"👤 **{target_game_player}** ({player_hand}打者) の視点で表示中"
            )
            gdf = db_game[db_game[game_player_col] == target_game_player].copy()
            if not gdf.empty:
                gdf["Date_Only_Str"] = gdf["DateTime"].astype(str).str.slice(0, 10)
                gdf["DateTime_Parsed"] = pd.to_datetime(
                    gdf["Date_Only_Str"], format="%Y-%m-%d", errors="coerce"
                )
                valid_dates = gdf["DateTime_Parsed"].dropna()
                if valid_dates.empty:
                    st.error(
                        "⚠️ データの「DateTime」列から日付を読み取れませんでした。Excelデータ自体の1列目（時間列など）が空欄になっていないか確認してください。"
                    )
                else:
                    min_date = valid_dates.min().date()
                    max_date = valid_dates.max().date()
                    period_preset = st.selectbox(
                        "📅 分析対象の期間を選択",
                        [
                            "全期間",
                            "当日",
                            "直近1週間",
                            "直近1ヶ月",
                            "直近3ヶ月",
                            "直近6ヶ月",
                            "直近1年間",
                            "日付を直接指定",
                        ],
                        key="period_preset_tab4",
                    )
                    if period_preset == "全期間":
                        start_date, end_date = min_date, max_date
                    elif period_preset == "当日":
                        start_date, end_date = max_date, max_date
                    elif period_preset == "直近1週間":
                        start_date, end_date = (
                            max_date - datetime.timedelta(days=7),
                            max_date,
                        )
                    elif period_preset == "直近1ヶ月":
                        start_date, end_date = (
                            max_date - datetime.timedelta(days=30),
                            max_date,
                        )
                    elif period_preset == "直近3ヶ月":
                        start_date, end_date = (
                            max_date - datetime.timedelta(days=90),
                            max_date,
                        )
                    elif period_preset == "直近6ヶ月":
                        start_date, end_date = (
                            max_date - datetime.timedelta(days=180),
                            max_date,
                        )
                    elif period_preset == "直近1年間":
                        start_date, end_date = (
                            max_date - datetime.timedelta(days=365),
                            max_date,
                        )
                    else:
                        selected_date_range = st.date_input(
                            "📅 期間を直接指定",
                            value=(min_date, max_date),
                            min_value=min_date,
                            max_value=max_date,
                            key="date_range_tab4",
                        )
                        if (
                            isinstance(selected_date_range, tuple)
                            and len(selected_date_range) == 2
                        ):
                            start_date, end_date = selected_date_range
                        else:
                            start_date, end_date = min_date, max_date
                    gdf = gdf[
                        (gdf["DateTime_Parsed"].dt.date >= start_date)
                        & (gdf["DateTime_Parsed"].dt.date <= end_date)
                    ].copy()
                    if gdf.empty:
                        st.warning(
                            "選択された期間に一致するデータがありません。期間を変更してください。"
                        )
                    else:
                        raw_cats = sorted(
                            gdf["試合区別"].dropna().unique().tolist()
                        )
                        game_cats = ["全試合"] + raw_cats
                        with c2:
                            selected_cat = st.selectbox(
                                "試合種別を選択", game_cats, key="cat_tab4"
                            )
                        if selected_cat == "全試合":
                            cat_filtered_df = gdf.copy()
                        else:
                            cat_filtered_df = gdf[
                                gdf["試合区別"] == selected_cat
                            ].copy()
                        opponent_col = cat_filtered_df.columns[0]
                        cat_filtered_df["Match_Label"] = (
                            cat_filtered_df[opponent_col].astype(str)
                            + " ("
                            + cat_filtered_df["DateTime"].astype(str).str[:10]
                            + ")"
                        )
                        match_options = ["全試合合計"] + sorted(
                            cat_filtered_df["Match_Label"].unique().tolist(),
                            reverse=True,
                        )
                        with c3:
                            selected_match = st.selectbox(
                                "試合（対戦相手）を選択",
                                match_options,
                                key="match_tab4",
                            )
                        if selected_match == "全試合合計":
                            final_gdf = cat_filtered_df.copy()
                            display_title = f"📊 {selected_cat} 合計データ"
                        else:
                            final_gdf = cat_filtered_df[
                                cat_filtered_df["Match_Label"] == selected_match
                            ].copy()
                            display_title = f"⚡️ {selected_match}"
                        if not final_gdf.empty:
                            st.markdown(f"### {display_title}")
                            keywords_h = [
                                "速度",
                                "角度",
                                "効率",
                                "パワー",
                                "時間",
                                "スピード",
                                "飛距離",
                                "G)",
                                "度",
                                "加速",
                            ]
                            valid_metrics_h = [
                                c
                                for c in final_gdf.columns
                                if any(k in str(c) for k in keywords_h)
                            ]
                            valid_metrics_h = [
                                c
                                for c in valid_metrics_h
                                if pd.to_numeric(final_gdf[c], errors="coerce")
                                .dropna()
                                .any()
                            ]
                            target_metric_h = st.selectbox(
                                "分析する指標を選択",
                                valid_metrics_h,
                                key="m_tab4_h",
                            )
                            if (
                                "手の最大スピード" in target_metric_h
                                and "バットスピード (km/h)" in final_gdf.columns
                            ):
                                final_gdf[target_metric_h] = pd.to_numeric(
                                    final_gdf["バットスピード (km/h)"],
                                    errors="coerce",
                                ) / pd.to_numeric(
                                    final_gdf[target_metric_h], errors="coerce"
                                )
                            else:
                                final_gdf[target_metric_h] = pd.to_numeric(
                                    final_gdf[target_metric_h], errors="coerce"
                                )
                            SMALLER_IS_BETTER = any(
                                k in target_metric_h
                                for k in ["時間", "度", "誤差", "ブレ"]
                            )
                            final_gdf["StrikeZoneX"] = pd.to_numeric(
                                final_gdf["StrikeZoneX"], errors="coerce"
                            )
                            final_gdf["StrikeZoneY"] = pd.to_numeric(
                                final_gdf["StrikeZoneY"], errors="coerce"
                            )
                            strike_col = final_gdf.columns[2]
                            final_gdf[strike_col] = pd.to_numeric(
                                final_gdf[strike_col], errors="coerce"
                            )
                            df_early = final_gdf[final_gdf[strike_col] != 2].copy()
                            df_two = final_gdf[final_gdf[strike_col] == 2].copy()

                            def get_stats(target_df, metric, smaller_better):
                                vdf = target_df.dropna(subset=[metric])
                                if vdf.empty:
                                    return 0, 0, 0
                                avg = vdf[metric].mean()
                                best = (
                                    vdf[metric].min()
                                    if smaller_better
                                    else vdf[metric].max()
                                )
                                return avg, best, len(vdf)

                            avg_total, best_total, cnt_total = get_stats(
                                final_gdf, target_metric_h, SMALLER_IS_BETTER
                            )
                            avg_early, best_early, cnt_early = get_stats(
                                df_early, target_metric_h, SMALLER_IS_BETTER
                            )
                            avg_two, best_two, cnt_two = get_stats(
                                df_two, target_metric_h, SMALLER_IS_BETTER
                            )
                            fmt = (
                                "{:.3f}"
                                if "時間" in target_metric_h
                                else (
                                    "{:.2f}"
                                    if "手の最大スピード" in target_metric_h
                                    else "{:.1f}"
                                )
                            )
                            label_best = (
                                "最小(Best)" if SMALLER_IS_BETTER else "最高(Best)"
                            )
                            st.markdown(
                                f"##### 📈 ストライク状況別比較 ({target_metric_h})"
                            )
                            sum_c1, sum_c2, sum_c3 = st.columns(3)
                            with sum_c1:
                                st.markdown(
                                    "<div style='text-align: center; font-weight: bold;'>🔹 全体</div>",
                                    unsafe_allow_html=True,
                                )
                                sc1, sc2 = st.columns(2)
                                sc1.metric("平均", fmt.format(avg_total))
                                sc2.metric(label_best, fmt.format(best_total))
                                st.caption(f"計 {cnt_total} 打席")
                            with sum_c2:
                                st.markdown(
                                    "<div style='text-align: center; font-weight: bold; color: #2ecc71;'>🟢 0, 1ストライク</div>",
                                    unsafe_allow_html=True,
                                )
                                sc3, sc4 = st.columns(2)
                                sc3.metric("平均", fmt.format(avg_early))
                                sc4.metric(label_best, fmt.format(best_early))
                                st.caption(f"計 {cnt_early} 打席")
                            with sum_c3:
                                st.markdown(
                                    "<div style='text-align: center; font-weight: bold; color: #e74c3c;'>🔴 2ストライク</div>",
                                    unsafe_allow_html=True,
                                )
                                sc5, sc6 = st.columns(2)
                                sc5.metric("平均", fmt.format(avg_two))
                                sc6.metric(label_best, fmt.format(best_two))
                                st.caption(f"計 {cnt_two} 打席")
                            st.markdown("---")
                            view_mode = st.radio(
                                "表示するヒートマップの状況を選択",
                                ["全状況", "0,1ストライク", "2ストライク"],
                                horizontal=True,
                            )
                            if view_mode == "0,1ストライク":
                                vdf_h = df_early.dropna(
                                    subset=[
                                        "StrikeZoneX",
                                        "StrikeZoneY",
                                        target_metric_h,
                                    ]
                                ).copy()
                            elif view_mode == "2ストライク":
                                vdf_h = df_two.dropna(
                                    subset=[
                                        "StrikeZoneX",
                                        "StrikeZoneY",
                                        target_metric_h,
                                    ]
                                ).copy()
                            else:
                                vdf_h = final_gdf.dropna(
                                    subset=[
                                        "StrikeZoneX",
                                        "StrikeZoneY",
                                        target_metric_h,
                                    ]
                                ).copy()
                            st.subheader(f"🎯 コース別詳細分析 ({view_mode})")
                            inner_side = "右側" if player_hand == "左" else "左側"
                            outer_side = "左側" if player_hand == "左" else "右側"
                            st.caption(
                                f"※{player_hand}打者目線: {inner_side}が内角 / {outer_side}が外角"
                            )
                            if not vdf_h.empty:
                                fig_heat_g = go.Figure()
                                fig_heat_g.add_shape(
                                    type="rect",
                                    x0=SZ_X_MIN,
                                    x1=SZ_X_MAX,
                                    y0=SZ_Y_MIN,
                                    y1=SZ_Y_MAX,
                                    fillcolor="#222",
                                    line_width=1,
                                    layer="below",
                                )
                                grid_val_g = np.zeros((3, 3))
                                grid_count_g = np.zeros((3, 3))
                                for _, row in vdf_h.iterrows():
                                    x, y = row["StrikeZoneX"], row["StrikeZoneY"]
                                    if x < SZ_X_TH1:
                                        c_raw = 0
                                    elif x <= SZ_X_TH2:
                                        c_raw = 1
                                    else:
                                        c_raw = 2
                                    c = (2 - c_raw) if player_hand == "左" else c_raw
                                    if y > SZ_Y_TH2:
                                        r = 0
                                    elif y > SZ_Y_TH1:
                                        r = 1
                                    else:
                                        r = 2
                                    grid_val_g[r, c] += row[target_metric_h]
                                    grid_count_g[r, c] += 1
                                display_grid_g = np.where(
                                    grid_count_g > 0, grid_val_g / grid_count_g, 0
                                )
                                w = (SZ_X_MAX - SZ_X_MIN) / 3
                                h_grid = (SZ_Y_MAX - SZ_Y_MIN) / 3
                                for r_idx in range(3):
                                    for c_idx in range(3):
                                        x0, x1 = (
                                            SZ_X_MIN + c_idx * w,
                                            SZ_X_MIN + (c_idx + 1) * w,
                                        )
                                        y1 = SZ_Y_MAX - r_idx * h_grid
                                        y0 = y1 - h_grid
                                        v = display_grid_g[r_idx, c_idx]
                                        cnt = int(grid_count_g[r_idx, c_idx])
                                        color, f_color = get_color(
                                            v, target_metric_h, row_idx=r_idx
                                        )
                                        fig_heat_g.add_shape(
                                            type="rect",
                                            x0=x0,
                                            x1=x1,
                                            y0=y0,
                                            y1=y1,
                                            fillcolor=color,
                                            line=dict(color="#444", width=2),
                                        )
                                        if v > 0:
                                            txt = fmt.format(v)
                                            fig_heat_g.add_annotation(
                                                x=(x0 + x1) / 2,
                                                y=(y0 + y1) / 2 + (h_grid * 0.15),
                                                text=txt,
                                                showarrow=False,
                                                font=dict(
                                                    size=21,
                                                    color=f_color,
                                                    weight="bold",
                                                ),
                                            )
                                            fig_heat_g.add_annotation(
                                                x=(x0 + x1) / 2,
                                                y=(y0 + y1) / 2 - (h_grid * 0.2),
                                                text=f"{cnt}打席",
                                                showarrow=False,
                                                font=dict(size=10, color=f_color),
                                            )
                                fig_heat_g.update_layout(
                                    width=420,
                                    height=500,
                                    xaxis=dict(
                                        visible=False,
                                        range=[SZ_X_MIN - 18, SZ_X_MAX + 18],
                                        scaleanchor="y",
                                        scaleratio=1.0,
                                    ),
                                    yaxis=dict(
                                        visible=False,
                                        range=[SZ_Y_MIN - 10, SZ_Y_MAX + 10],
                                    ),
                                    plot_bgcolor="rgba(0,0,0,0)",
                                    margin=dict(l=10, r=10, t=10, b=0),
                                )
                                st.plotly_chart(
                                    fig_heat_g, config={"displayModeBar": False}
                                )
                            else:
                                st.warning(f"{view_mode} の有効なデータがありません。")
                            st.markdown("---")
                            st.write("🔍 **詳細データ一覧**")
                            cols_idx = list(range(1, 6)) + list(
                                range(9, len(final_gdf.columns) - 1)
                            )
                            st.dataframe(
                                final_gdf.iloc[:, cols_idx],
                                use_container_width=True,
                            )
                        else:
                            st.warning("条件に一致するデータがありません。")
            else:
                st.warning(
                    f"{target_game_player} の試合データは見つかりませんでした。"
                )
        else:
            st.info("試合データ (game_data.csv) が登録されていません。")
