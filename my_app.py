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
COURSE_EXCLUDED_METRICS = [
    "オンプレーンスコア",
    "体とバットの角度スコア",
    "体の回転による加速スコア",
    "オンプレーン効率",
]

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

# --- 選手別 育成シート定義（「、」で区切っていた目標も1項目ずつ縦並びに分割） ---
DEVELOPMENT_SHEETS = {
    "#1 熊田 任洋": [
        (
            "(打撃)",
            [
                ("OPS1.000以上", None),
                ("バットスピード試合平均107km/h以上", "game_bat_speed_avg"),
                ("出塁率.500以上", None),
            ],
        ),
        (
            "(守備)",
            [
                ("失策3以内", None),
                ("守備率99%以上", None),
            ],
        ),
        ("(走塁)", [("盗塁10以上", None)]),
    ],
    "#2 逢澤 崚介": [
        (
            "(攻撃)",
            [
                ("出塁率.500", None),
                ("長打率.550", None),
                ("2スト出塁率.400以上", None),
                ("アッパースイング度8~12度", "practice_upper_avg"),
            ],
        ),
        (
            "(守備)",
            [
                ("捕球ミス0", None),
                ("ショートスロー乱れ0", None),
            ],
        ),
        (
            "(走塁)",
            [
                ("全試合盗塁企画数10回", None),
                ("決断シャッフルGO企画5回", None),
            ],
        ),
    ],
    "#3 三塚 武蔵": [
        (
            "(攻撃)",
            [
                ("長打率.500", None),
                ("ワンショット率20%", None),
                ("0,1S時スイングスピード平均116km/h", "game_01s_bat_speed_avg"),
                ("監督がサインを出せるようにする", None),
            ],
        ),
        ("(守備)", [("守備率99%以上", None)]),
        ("(走塁)", [("盗塁タイム3.34秒", None)]),
    ],
    "#4 北村 祥治": [
        ("(攻撃)", [("2ストライク後出塁率.380", None)]),
        (
            "(守備)",
            [
                ("守備率100%", None),
                ("球際率80%", None),
            ],
        ),
    ],
    "#5 前田 健伸": [
        (
            "(攻撃)",
            [
                ("OPS.900以上", None),
                ("長打率.500", None),
                ("2ストライク後出塁率.333", None),
                ("ワンショット率15%以上", None),
            ],
        ),
        ("(守備)", [("年間守備率98.5%", None)]),
    ],
    "#6 佐藤 勇基": [
        (
            "(攻撃)",
            [
                ("OPS.800以上", None),
                ("1球BT70%以上", None),
            ],
        ),
        (
            "(守備)",
            [
                ("年間守備率99.5%以上", None),
                ("球際捕球率80%以上", None),
            ],
        ),
        (
            "(走塁)",
            [
                ("インパクト主動2塁⇨ホーム6.6秒以下", None),
                ("動く前盗塁企画5", None),
            ],
        ),
    ],
    "#7 西村 友哉": [
        (
            "(攻撃)",
            [
                ("出塁率.400以上", None),
                ("2ストライク後出塁率.300", None),
            ],
        ),
        ("(守備)", [("全試合補殺率70%以上", None)]),
        ("(走塁)", [("JABA10盗塁", None)]),
    ],
    "#8 和田 佳大": [
        (
            "(攻撃)",
            [
                ("ワンショット率23%", None),
                ("QAB60%", None),
            ],
        ),
        ("(守備)", [("守備率99.2%", None)]),
        ("(走塁)", [("JABA盗塁数6個", None)]),
    ],
    "#9 今泉 颯太": [
        (
            "(攻撃)",
            [
                ("長打率.500", None),
                ("2ストライク後出塁率.350", None),
                ("得点圏打率.333", None),
            ],
        ),
        (
            "(守備)",
            [
                ("失策3", None),
                ("送球ミス0", None),
            ],
        ),
        (
            "(走塁)",
            [
                ("盗塁全試合10個以上", None),
                ("20mTTタイム2.94以内", None),
            ],
        ),
    ],
    "#10 福井 章吾": [
        (
            "(攻撃)",
            [
                ("QAB55%以上", None),
                ("出塁率.350", None),
            ],
        ),
        (
            "(守備)",
            [
                ("後逸率0.25%以下", None),
                ("2塁送球60%以上", None),
                ("盗塁阻止率60%以上", None),
            ],
        ),
    ],
    "#22 高祖 健輔": [
        ("(攻撃)", [("QAB55%以上", None)]),
        ("(守備)", [("後輩捕手の知識UP", None)]),
    ],
    "#23 箱山 遥人": [
        (
            "(攻撃)",
            [
                ("OPS.680以上", None),
                ("ワンショット率15%以上", None),
                ("2S後出塁率.330以上", None),
                ("打球速度170km/h以上", "practice_ev_max"),
            ],
        ),
        (
            "(守備)",
            [
                ("盗塁阻止率60%以上", None),
                ("ストライク率70%以上", None),
                ("後逸率95%以上", None),
                ("年間基礎練習2.5万球", None),
            ],
        ),
    ],
    "#27 小畑 尋規": [
        ("(攻撃)", [("AB打球率30%", None)]),
        ("(守備)", [("守備率100%", None)]),
    ],
}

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

KMH_TO_MPH = 0.621
BLASTS_COL = "Blasts"
SQUARED_UP = "ミート力(Squared Up %)"
SQUARED_UP_RATIO = "_squared_up_ratio"
PERIODS = ["最新7日分", "最新30日分", "全期間"]
PERIOD_DAYS = {"最新7日分": 7, "最新30日分": 30, "全期間": None}


def _build_pw_to_player_map():
    mapping = {}
    for p in PLAYERS:
        m = re.match(r"^#(\d+)\s+", p)
        if m:
            num = m.group(1)
            mapping[f"{PW}{num}"] = p
    return mapping


PW_TO_PLAYER = _build_pw_to_player_map()


def _filter_valid_players(player_list):
    """'練習' や空文字を選手リストから除外"""
    out = []
    for p in player_list:
        s = str(p).strip()
        if not s or s.lower() == "nan" or s == "練習" or "練習" in s:
            continue
        out.append(s)
    return out


def sort_players_by_number(player_list):
    def extract_num(s):
        match = re.search(r"#(\d+)", s)
        return int(match.group(1)) if match else 999

    return sorted(player_list, key=extract_num)


def _order_players_with_login(player_list, login_player=None):
    """背番号順にしつつ、ログイン選手を先頭に配置"""
    sorted_list = sort_players_by_number(_filter_valid_players(player_list))
    if not login_player:
        return sorted_list
    resolved = _resolve_player_option(login_player, sorted_list)
    if resolved in sorted_list:
        return [resolved] + [p for p in sorted_list if p != resolved]
    return sorted_list


def _is_login_player(name, login_player):
    if not login_player or not name:
        return False
    if name == login_player:
        return True
    m1 = re.match(r"^(#\d+)\b", str(name).strip())
    m2 = re.match(r"^(#\d+)\b", str(login_player).strip())
    return bool(m1 and m2 and m1.group(1) == m2.group(1))


def _filter_df_by_year(df, year_str):
    if df is None or df.empty or "DateTime" not in df.columns:
        return pd.DataFrame() if df is None else df.copy()
    years = df["DateTime"].astype(str).str.extract(r"(\d{4})")[0]
    return df[years == str(year_str)].copy()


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


def is_model_fitted(model):
    if model is None:
        return False
    try:
        check_is_fitted(model)
        return True
    except Exception:
        return False


def create_fallback_knn_model():
    X_data, y_data = [], []
    for spd in range(40, 120, 3):
        for ang in range(-20, 60, 2):
            X_data.append([spd, ang])
            if spd >= 95 and 22 <= ang <= 35:
                y_data.append("HR")
            elif spd >= 90 and 10 <= ang <= 25:
                y_data.append("2B" if (spd >= 102 and 15 <= ang <= 28) else "1B")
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
        .str.replace("mph", "", case=False)
        .str.replace("°", "")
        .str.strip(),
        errors="coerce",
    )


def calculate_xwoba_xba_df(df, model):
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
    speed_kph = pd.to_numeric(
        df[speed_col]
        .astype(str)
        .str.replace("km/h", "", case=False)
        .str.replace("kmh", "", case=False)
        .str.strip(),
        errors="coerce",
    )
    angle = pd.to_numeric(
        df[angle_col].astype(str).str.replace("°", "").str.strip(),
        errors="coerce",
    )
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
            xwoba_preds = (
                (p_1B * W_1B) + (p_2B * W_2B) + (p_3B * W_3B) + (p_HR * W_HR)
            )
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


def convert_course_to_coord(course_str):
    if pd.isna(course_str):
        return None, None
    course_str = str(course_str)
    x = -19.2 if "内" in course_str else (19.2 if "外" in course_str else 0)
    y = 99.1 if "高め" in course_str else (55.8 if "低め" in course_str else 77.5)
    return x, y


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


def _lerp_rgb(c1, c2, t):
    t = float(np.clip(t, 0.0, 1.0))
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def _meat_gradient_color(val: float):
    """ミート力(%)の色付け:
    50%以下: 濃い青, 50-65%: 濃い青→白, 60-70%付近(65%): 白, 65-80%: 白→濃い赤, 80%以上: 濃い赤"""
    dark_blue = (0, 0, 255)
    white = (255, 255, 255)
    dark_red = (255, 0, 0)
    if val <= 50.0:
        rgb = dark_blue
    elif val < 65.0:
        rgb = _lerp_rgb(dark_blue, white, (val - 50.0) / 15.0)
    elif val <= 80.0:
        rgb = _lerp_rgb(white, dark_red, (val - 65.0) / 15.0)
    else:
        rgb = dark_red
    luminance = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    fg = "black" if luminance > 145 else "white"
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.92)", fg


def get_color(val, metric_name, row_idx=None, eff_val=None):
    if val == 0 or pd.isna(val):
        return "rgba(255, 255, 255, 0.1)", "white"
    if "ミート力" in metric_name:
        return _meat_gradient_color(float(val))
    if "Blasts" in metric_name:
        if val >= 180.0:
            return "rgba(255, 0, 0, 0.9)", "white"
        elif val >= 165.0:
            return "rgba(255, 182, 193, 0.9)", "black"
        elif val >= 150.0:
            return "rgba(255, 255, 255, 0.9)", "black"
        elif val >= 135.0:
            return "rgba(173, 216, 230, 0.9)", "black"
        else:
            return "rgba(0, 0, 255, 0.9)", "white"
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


def add_squared_up(df):
    """1球ごとに打球速度・バットスピード・投球速度が3つとも揃っている打球のみ計算。
    比率 >= 0.95 なら 100.0、未満なら 0.0 を格納し、平均で95%以上の割合(%)になる。"""
    if df is None or df.empty:
        return df
    exit_col = _resolve_col(df.columns, "打球速度")
    bat_col = _resolve_col(df.columns, "バットスピード")
    pitch_col = _resolve_col(df.columns, "投球速度")
    if not (exit_col and bat_col and pitch_col):
        return df
    ev = _to_num(df[exit_col])
    bat = _to_num(df[bat_col])
    pitch = _to_num(df[pitch_col])
    denom = bat * 1.23 + pitch * 0.23
    valid = (
        ev.notna()
        & bat.notna()
        & pitch.notna()
        & (ev > 0)
        & (bat > 0)
        & (pitch > 0)
        & (denom > 0)
    )
    ratio = pd.Series(np.nan, index=df.index, dtype=float)
    ratio.loc[valid] = ev.loc[valid] / denom.loc[valid]
    is_sq = pd.Series(np.nan, index=df.index, dtype=float)
    is_sq.loc[valid] = np.where(ratio.loc[valid] >= 0.95, 100.0, 0.0)
    df = df.copy()
    if SQUARED_UP in df.columns:
        df[SQUARED_UP] = is_sq
    else:
        insert_pos = max(0, len(df.columns) - 1)
        df.insert(insert_pos, SQUARED_UP, is_sq)
    df[SQUARED_UP_RATIO] = ratio
    return df


def compute_blasts_series(df, meat_col=SQUARED_UP, bat_col=None):
    """指定範囲内のミート力(平均%)を参照して Blasts を算出する。
    例: ミート力85%・バットスピード104km/h -> 0.85 * 100 + 104 * 0.621 = 149.584
    """
    if df is None or df.empty:
        return pd.Series(dtype=float)
    if bat_col is None:
        bat_col = _resolve_col(df.columns, "バットスピード")
    if bat_col is None:
        return pd.Series(np.nan, index=df.index, dtype=float)
    bat_mph = _to_num(df[bat_col]) * KMH_TO_MPH
    meat_series = (
        _to_num(df[meat_col])
        if (meat_col and meat_col in df.columns)
        else pd.Series(np.nan, index=df.index, dtype=float)
    )
    range_meat_pct = meat_series.dropna().mean()
    if pd.isna(range_meat_pct):
        return pd.Series(np.nan, index=df.index, dtype=float)
    if range_meat_pct <= 1.0:
        range_meat_pct = range_meat_pct * 100.0
    blasts = (range_meat_pct / 100.0) * 100.0 + bat_mph
    return blasts.where(bat_mph.notna())


def add_blasts_to_df(df, meat_col=SQUARED_UP):
    if df is None or df.empty:
        return df
    out = df.copy()
    out[BLASTS_COL] = compute_blasts_series(out, meat_col=meat_col)
    return out


def latest_days(df, player_col, n_days, day_col=None, skip=0):
    if df is None or df.empty or n_days is None:
        return df
    if day_col is None:
        days = pd.to_datetime(
            df["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0],
            errors="coerce",
        )
    else:
        days = df[day_col]
    order = days.groupby(df[player_col]).rank(method="dense", ascending=False)
    return df[(order > skip) & (order <= skip + n_days)]


def leaderboard_html(rows, fmt, unit, mode, login_player=None):
    top = max((abs(r["value"]) for r in rows), default=0) or 1
    medal = {1: "🥇", 2: "🥈", 3: "🥉"}
    html = "<div class='lb'>"
    for r in rows:
        width = max(3, abs(r["value"]) / top * 100)
        is_me = _is_login_player(r["player"], login_player)
        cls = (f" p{r['rank']}" if r["rank"] <= 3 else "") + (" me" if is_me else "")
        me_badge = " <span class='lb-me-badge'>YOU</span>" if is_me else ""
        html += (
            f"<div class='lb-row{cls}'><div class='lb-rank'>{medal.get(r['rank'], r['rank'])}</div>"
            f"<div class='lb-main'><div class='lb-name'>{_esc(r['player'])}{me_badge}</div>"
            f"<div class='lb-bar'><i style='width:{width:.0f}%'></i></div></div>"
            f"<div class='lb-val'><small>{mode}</small><b>{r['value']:{fmt}}</b> {unit}</div>"
            f"<div class='lb-sub'>{r['sub']}<br>n={r['n']}</div></div>"
        )
    return html + "</div>"


LB_CSS = """
<style>
.lb{display:flex;flex-direction:column;gap:6px}
.lb-row{display:grid;grid-template-columns:46px minmax(0,1fr) 150px 110px;gap:12px;align-items:center;
  padding:8px 14px;border-radius:12px;color:#fff;background:linear-gradient(135deg,#1e293b,#0f172a);
  border:1px solid rgba(255,255,255,.12)}
.lb-row.p1{background:linear-gradient(120deg,#92400e,#0f172a 75%);border-color:#fbbf24;box-shadow:0 0 14px rgba(251,191,36,.35)}
.lb-row.p2{background:linear-gradient(120deg,#475569,#0f172a 75%);border-color:#cbd5e1}
.lb-row.p3{background:linear-gradient(120deg,#7c2d12,#0f172a 75%);border-color:#d97706}
.lb-row.me{background:linear-gradient(120deg,#0369a1,#0f172a 78%) !important;border:2px solid #38bdf8 !important;
  box-shadow:0 0 18px rgba(56,189,248,.6) !important}
.lb-me-badge{display:inline-block;margin-left:6px;padding:1px 8px;border-radius:999px;
  background:#38bdf8;color:#0f172a;font-size:.65rem;font-weight:900;vertical-align:middle}
.lb-rank{font-size:1.35rem;font-weight:900;text-align:center}
.lb-name{font-weight:800;margin-bottom:4px}
.lb-bar{height:7px;border-radius:99px;background:rgba(255,255,255,.12);overflow:hidden}
.lb-bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#3b82f6,#22d3ee)}
.p1 .lb-bar i{background:linear-gradient(90deg,#f59e0b,#fde68a)}
.me .lb-bar i{background:linear-gradient(90deg,#38bdf8,#a5f3fc)}
.lb-val{text-align:right;white-space:nowrap}.lb-val small{display:block;font-size:.62rem;opacity:.7;letter-spacing:.1em}
.lb-val b{font-size:1.5rem;font-weight:900}
.lb-sub{font-size:.74rem;opacity:.85;text-align:right}
@media (max-width:640px){.lb-row{grid-template-columns:32px minmax(0,1fr) 92px;gap:8px}.lb-sub{display:none}}
</style>
"""

# =========================================================
# 🏠 ホームタブ
# =========================================================
HOME_METRICS = [
    ("バットスピード", "バットスピード", False, 1, "km/h"),
    ("スイング時間", "スイング時間", True, 3, "秒"),
    ("打球速度", "打球速度", False, 1, "km/h"),
    ("ミート力", SQUARED_UP, False, 1, "%"),
    (BLASTS_COL, BLASTS_COL, False, 1, ""),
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
HOME_DEFAULT_PERIOD = "最新30日分"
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


@st.cache_data(show_spinner=False)
def prepare_home_data(df, _model):
    if df is None or df.empty:
        return pd.DataFrame(), {}
    d = calculate_xwoba_xba_df(df.copy(), _model)
    d = add_blasts_to_df(d)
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
    tidy = tidy[
        tidy["player"].notna()
        & (tidy["player"] != "nan")
        & (~tidy["player"].astype(str).str.contains("練習", na=False))
    ].copy()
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
        Average="mean", Best=("min" if smaller else "max"), スイング数="count"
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
    t = t.sort_values("Average", ascending=m["smaller"]).head(3)
    rows = [
        (r["player"], _fmt_val(r["Average"], m["digits"], m["unit"]))
        for _, r in t.iterrows()
    ]
    return rows, "Average" + ("（小さいほど上位）" if m["smaller"] else "")


def top3_card(title, sub, rows, random_badge=False, login_player=None):
    medals = ["🥇", "🥈", "🥉"]
    badge = "<span class='hm-badge'>🎲 今日の注目指標</span>" if random_badge else ""
    body_parts = []
    for i, (p, v) in enumerate(rows):
        is_me = _is_login_player(p, login_player)
        row_style = (
            "background:rgba(56,189,248,.22);border-radius:6px;padding:5px 6px;border:1px solid #38bdf8;"
            if is_me
            else ""
        )
        me_tag = " <span class='hm-me-tag'>YOU</span>" if is_me else ""
        body_parts.append(
            f"<div class='hm-row' style='{row_style}'><span>{medals[i]} {_short_name(p)}{me_tag}</span>"
            f"<b>{_esc(v)}</b></div>"
        )
    body = "".join(body_parts) or "<div class='hm-sub'>対象データがありません</div>"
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
.hm-me-tag{display:inline-block;background:#38bdf8;color:#0f172a;border-radius:999px;
  padding:0 6px;font-size:.65rem;font-weight:900;margin-left:4px}
.hm-photo-tile{background:rgba(15,23,42,.85);border-radius:10px;overflow:hidden;
  border:1px solid rgba(255,255,255,.14);text-align:center;margin-bottom:4px}
.hm-photo-tile.me{border:2px solid #38bdf8;box-shadow:0 0 14px rgba(56,189,248,.6)}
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
        f"<div class='hm-sub'>{head} 週Average "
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
            f"<span class='hm-sub2'>（週Average "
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


def _pick_random_players(candidates, count, previous=None, required_player=None):
    req = (
        _resolve_player_option(required_player, candidates)
        if required_player
        else None
    )
    if req and req in candidates:
        others = [p for p in candidates if p != req]
        k = max(0, count - 1)
        picked_others = random.sample(others, min(k, len(others)))
        return [req] + picked_others
    if len(candidates) <= count:
        return list(candidates)
    prev_set = set(previous or [])
    picked = random.sample(candidates, count)
    for _ in range(8):
        picked = random.sample(candidates, count)
        if set(picked) != prev_set:
            return picked
    return picked


def render_home_photo_strip(active_players, login_player=None):
    candidates = [
        p for p in _filter_valid_players(active_players) if _get_player_photo_url(p)
    ]
    if not candidates:
        candidates = list(PLAYER_PHOTOS.keys())
    if login_player and _get_player_photo_url(login_player):
        resolved_login = _resolve_player_option(login_player, candidates)
        if resolved_login not in candidates:
            candidates = [resolved_login] + candidates
    if not candidates:
        return
    count = min(6, len(candidates))
    current_strip = st.session_state.get("home_photo_strip")
    valid_strip = [
        p
        for p in (current_strip or [])
        if p in candidates and _get_player_photo_url(p)
    ]
    need_login_in_strip = bool(
        login_player
        and _get_player_photo_url(login_player)
        and not any(_is_login_player(p, login_player) for p in valid_strip)
    )
    if (
        len(valid_strip) < count
        or need_login_in_strip
        or st.session_state.pop("_shuffle_home_strip", False)
    ):
        valid_strip = _pick_random_players(
            candidates, count, current_strip, required_player=login_player
        )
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
            is_me = _is_login_player(p, login_player)
            me_cls = " me" if is_me else ""
            me_tag = " <span class='hm-me-tag'>YOU</span>" if is_me else ""
            with col:
                st.markdown(
                    f"<div class='hm-photo-tile{me_cls}'>"
                    f"<img src='{uri}' alt='{_esc(p)}' />"
                    f"<div class='hm-photo-label'>{_esc(p)}{me_tag}</div>"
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


def render_home_tab(db_df, model, is_admin=False, login_player=None):
    st.markdown(HOME_CSS + TICKER_CSS + LB_CSS, unsafe_allow_html=True)
    active_players = (
        _filter_valid_players(db_df["Player Name"].dropna().unique().tolist())
        if db_df is not None and not db_df.empty and "Player Name" in db_df.columns
        else []
    )
    render_home_photo_strip(active_players, login_player=login_player)
    st.markdown("<div class='hm-hero-title'>Home</div>", unsafe_allow_html=True)
    if db_df is None or db_df.empty:
        st.info("該当年の練習データがまだ登録されていません。")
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
                    PERIODS,
                    index=PERIODS.index(HOME_DEFAULT_PERIOD),
                    key="home_period",
                )
            with c2:
                sel_conds = st.multiselect(
                    "打撃条件", conds, default=default_conds, key="home_conds"
                )
            with c3:
                min_sw = st.number_input(
                    "ランキング最低n数",
                    min_value=1,
                    max_value=200,
                    value=HOME_MIN_SWINGS_DEFAULT,
                    key="home_minsw",
                )
            st.caption(
                f"既定: {HOME_DEFAULT_PERIOD} ／ 打撃条件 {'・'.join(HOME_FIXED_CONDS)} ／ "
                f"n≧{HOME_MIN_SWINGS_DEFAULT}。データ内の打撃条件: {', '.join(conds)}"
            )
    tidy = tidy_all[tidy_all["cond"].isin(sel_conds)]
    if tidy.empty:
        st.warning(
            "対象の打撃条件（1BT・BP・SBT）のデータがありません。"
            + ("管理者設定で打撃条件を確認してください。" if is_admin else "")
        )
        return
    latest_day = tidy["Day"].max()
    n_days = PERIOD_DAYS[period]
    if n_days:
        cur = latest_days(tidy, "player", n_days, day_col="Day")
        prv = latest_days(tidy, "player", n_days, day_col="Day", skip=n_days)
    else:
        cur, prv = tidy, tidy.iloc[0:0]
    st.caption(
        f"最終データ日: {latest_day:%Y-%m-%d}（{ago_txt}） ／ "
        f"対象選手 {tidy['player'].nunique()}名 ・ n={len(tidy)} ／ 期間は選手ごとのデータがある日で数えます"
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
        "チーム値＝選手ごとのAverageのAverage（"
        + period
        + "）。バッジは直前同期間との比較です。"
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
        f"集計期間: {period}（Averageで順位付け・n≧{int(min_sw)}）。右端は更新するたびに入れ替わるランダム指標です。"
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
                top3_card(label, sub, rows, label in rand, login_player=login_player),
                unsafe_allow_html=True,
            )
    with st.expander("📋 全選手のランキング（指標を選んで見る）"):
        data, all_metrics = prepare_overview_data(db_df, model)
        data = data[data["cond"].isin(sel_conds)]
        data = latest_days(data, "player", PERIOD_DAYS[period], day_col="Day")
        r1, r2 = st.columns([3, 2])
        with r1:
            rank_label = st.selectbox("指標", all_metrics, key="home_rank_metric")
        with r2:
            rank_mode = st.radio(
                "順位の基準",
                ["Average", "Best"],
                horizontal=True,
                key="home_rank_mode",
            )
        smaller = _is_smaller_better(rank_label)
        no_best = any(k in rank_label for k in OV_NO_BEST)
        is_upper = UPPER_KEY in rank_label
        if rank_mode == "Best" and no_best:
            st.caption("角度・方向の指標はBestを決められないため、Averageで表示しています。")
            rank_mode = "Average"
        work = data.dropna(subset=[rank_label])
        g = work.groupby("player")[rank_label].agg(["mean", "min", "max", "count"])
        g = g[g["count"] >= int(min_sw)]
        fmt = f".{_ov_fmt(rank_label)}f"
        unit = "%" if "ミート力" in rank_label else ""
        if g.empty:
            st.info("この期間に基準のn数を満たす選手がいません。")
        else:
            best = g["min"] if smaller else g["max"]
            if is_upper:
                hit = _hit_rate_series(work, rank_label).groupby(work["player"]).mean()
                value = (hit.reindex(g.index) * 100).dropna()
                fmt, unit, smaller, rank_mode = ".1f", "%", False, "的中率"
            else:
                value = g["mean"] if rank_mode == "Average" else best
            value = value.sort_values(ascending=smaller)
            ranks = value.rank(method="min", ascending=smaller).astype(int)
            rows = []
            for p, v in value.items():
                if is_upper:
                    sub = f"Average {g['mean'][p]:.1f}°"
                elif no_best:
                    sub = f"{g['min'][p]:{fmt}}〜{g['max'][p]:{fmt}}"
                elif rank_mode == "Best":
                    sub = f"Average {g['mean'][p]:{fmt}}"
                else:
                    sub = f"Best {best[p]:{fmt}}"
                rows.append(
                    dict(
                        rank=ranks[p],
                        player=p,
                        value=v,
                        sub=sub,
                        n=int(g["count"][p]),
                    )
                )
            st.markdown(
                leaderboard_html(rows, fmt, unit, rank_mode, login_player=login_player),
                unsafe_allow_html=True,
            )
    st.subheader("Topix")
    st.caption("週（月曜始まり）ごとのAverageで1位を判定。データのある週だけを数えます。")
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
            "週ごとの1位を判定できるデータがまだ足りません（2名以上が基準のn数を満たした週が必要です）。"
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
    for col_ui, (tr_title, line_color, _unit_lbl) in zip(tr_cols, tr_specs):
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
                    .agg(**{"Team Average": "mean", "トップ週Average": "max"})
                    .reset_index()
                )
                fig_u = go.Figure()
                fig_u.add_trace(
                    go.Scatter(
                        x=trend_u["Week"],
                        y=trend_u["トップ週Average"] * 100,
                        name="トップ(週Average)",
                        line=dict(color=line_color, width=3),
                        mode="lines+markers",
                    )
                )
                fig_u.add_trace(
                    go.Scatter(
                        x=trend_u["Week"],
                        y=trend_u["Team Average"] * 100,
                        name="Team Average",
                        line=dict(color="#60A5FA", width=2.5, dash="dot"),
                        mode="lines+markers",
                    )
                )
                fig_u.update_layout(
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                    hovermode="x unified",
                    xaxis=dict(tickformat="%m月", hoverformat="%m/%d"),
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
                    .agg(**{"Team Average": "mean", "トップ週Average": agg_best})
                    .reset_index()
                )
                fig_t = go.Figure()
                fig_t.add_trace(
                    go.Scatter(
                        x=trend["Week"],
                        y=trend["トップ週Average"],
                        name="トップ(週Average)",
                        line=dict(color=line_color, width=3),
                        mode="lines+markers",
                    )
                )
                fig_t.add_trace(
                    go.Scatter(
                        x=trend["Week"],
                        y=trend["Team Average"],
                        name="Team Average",
                        line=dict(color="#60A5FA", width=2.5, dash="dot"),
                        mode="lines+markers",
                    )
                )
                fig_t.update_layout(
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                    hovermode="x unified",
                    xaxis=dict(tickformat="%m月", hoverformat="%m/%d"),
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
# 👤 個人分析 ＞ 全項目一覧
# =========================================================
OV_KEYWORDS = [
    "ミート力",
    BLASTS_COL,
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
    "オンプレーン効率",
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
    ("ミート力", "ミート力", "squared_up"),
    ("パワー", "パワー", "power"),
]
OV_DIGITS3 = ["時間", "手の最大スピード", "xwOBA", "xBA"]
OV_NO_BEST = ["角度", "方向", "アッパー"]
OV_COLOR_RULES = [
    "ミート力",
    BLASTS_COL,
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
.ov-hex-banner{border-radius:14px;padding:12px 16px;margin:0 0 8px;
  box-shadow:0 2px 10px rgba(0,0,0,.22);font-weight:700;box-sizing:border-box}
.ov-hex-red{background:linear-gradient(120deg,#7f1d1d,#dc2626 55%,#f97316);color:#fff;
  border:2px solid #fbbf24;box-shadow:0 0 22px rgba(239,68,68,.65);font-size:1.02rem}
.ov-elite{display:inline-block;background:linear-gradient(135deg,#fde68a,#f59e0b);color:#7f1d1d;
  font-weight:900;border-radius:999px;padding:2px 12px;margin-right:8px}
.ov-photo-card.elite{background:linear-gradient(160deg,#b91c1c,#450a0a);border:3px solid #ef4444;
  box-shadow:0 0 24px rgba(239,68,68,.65)}
.st-key-hex_elite,.st-key-hex_normal{height:480px !important;box-sizing:border-box;
  border-radius:14px;padding:10px;display:flex;flex-direction:column;justify-content:space-between}
.st-key-hex_normal{border:1px solid rgba(255,255,255,.16);
  background:linear-gradient(160deg,#1e293b,#0f172a);box-shadow:0 4px 14px rgba(0,0,0,.3)}
.st-key-hex_elite{border:3px solid #ef4444 !important;
  background:radial-gradient(circle at 50% 45%,rgba(239,68,68,.20),rgba(127,29,29,.06));
  box-shadow:0 0 24px rgba(239,68,68,.45)}
.ov-hex-blue{background:#eff6ff;color:#1e3a8a;border:2px solid #3b82f6}
.ov-hex-white{background:#ffffff;color:#111827;border:2px solid #cbd5e1}
.ov-photo-card{height:480px;box-sizing:border-box;border-radius:14px;padding:12px;
  background:linear-gradient(135deg,#1e293b,#0f172a);border:1px solid rgba(255,255,255,.16);
  box-shadow:0 4px 14px rgba(0,0,0,.3);text-align:center;
  display:flex;flex-direction:column;justify-content:space-between}
.ov-photo-card img{border-radius:12px;height:416px;width:100%;object-fit:cover;object-position:top;display:block}
.ov-photo-cap{margin-top:8px;color:#fff;font-weight:700;font-size:1rem;line-height:1.2}
.ov-photo-empty{height:416px;display:flex;align-items:center;justify-content:center;
  border-radius:12px;background:rgba(255,255,255,.06);color:#cbd5e1;font-size:.95rem}
.ov-dev-card{height:480px;box-sizing:border-box;overflow-y:auto;border-radius:14px;padding:12px 14px;
  background:linear-gradient(160deg,#1e293b,#0f172a);
  border:1px solid rgba(96,165,250,.4);box-shadow:0 4px 14px rgba(0,0,0,.3);color:#fff}
.ov-dev-title{font-size:.98rem;font-weight:800;margin-bottom:8px;padding-bottom:6px;
  border-bottom:2px solid #3b82f6;color:#f8fafc}
.ov-dev-table{width:100%;border-collapse:collapse;font-size:.81rem;line-height:1.45}
.ov-dev-table th{background:rgba(59,130,246,.22);color:#e2e8f0;padding:6px 8px;
  border:1px solid rgba(255,255,255,.16);text-align:left;font-weight:800;position:sticky;top:0}
.ov-dev-table td{padding:6px 8px;border:1px solid rgba(255,255,255,.14);vertical-align:top}
.ov-dev-cat{display:inline-block;background:rgba(251,191,36,.2);color:#fde68a;
  border:1px solid rgba(251,191,36,.45);border-radius:4px;padding:0 5px;
  font-size:.72rem;font-weight:800;margin-bottom:3px}
.ov-dev-item{margin:2px 0}
.ov-dev-cur-val{color:#4ade80;font-weight:800;white-space:nowrap}
.ov-dev-cur-na{color:#94a3b8;font-size:.78rem;white-space:nowrap}
.ov-detail-box{border-radius:12px;padding:10px 14px;margin:4px 0 14px;
  background:rgba(36,59,85,.35);border:1px solid rgba(255,255,255,.16)}
.cb-hero-card{border-radius:16px;padding:14px;background:linear-gradient(135deg,#1e293b,#0f172a);
  border:1px solid rgba(255,255,255,.16);box-shadow:0 6px 18px rgba(0,0,0,.28);height:100%}
.cb-hero-photo{border-radius:12px;height:320px;width:100%;object-fit:cover;object-position:top;display:block}
.cb-hero-empty{height:260px;display:flex;align-items:center;justify-content:center;
  border-radius:12px;background:rgba(255,255,255,.06);color:#cbd5e1}
.cb-xba-box{margin-bottom:14px;border-radius:16px;padding:22px 24px;background:linear-gradient(135deg,#1d4ed8,#0f172a);
  border:1px solid rgba(255,255,255,.18);color:#fff;
  display:flex;flex-direction:column;justify-content:space-between;gap:14px}
.cb-xba-top{display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap}
.cb-xba-val{font-size:3.1rem;font-weight:900;line-height:1.05}
.cb-xba-meta{display:flex;gap:10px;flex-wrap:wrap;font-size:.92rem}
.cb-xba-chip{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22);
  border-radius:10px;padding:6px 12px}
.cb-best-rank-card{border-radius:16px;padding:22px 24px;
  background:linear-gradient(135deg,#334155,#0f172a);
  border:1px solid rgba(251,191,36,.45);color:#fff;
  display:flex;flex-direction:column;justify-content:space-between;gap:12px}
.cb-best-rank-badge{display:inline-block;background:linear-gradient(135deg,#f59e0b,#d97706);
  color:#111827;font-weight:900;font-size:1.05rem;padding:6px 14px;border-radius:999px}
.cb-grid-head{border-radius:12px;padding:12px 14px;margin-bottom:6px;
  background:linear-gradient(135deg,#1e293b,#0f172a);
  border:1px solid rgba(255,255,255,.16);color:#fff}
.cb-grid-top{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.cb-grid-title{font-size:.95rem;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cb-grid-avg{font-size:1.55rem;font-weight:900;color:#fbbf24;white-space:nowrap;line-height:1.1}
.cb-grid-stats{display:flex;justify-content:space-between;gap:6px 10px;font-size:.82rem;
  margin-top:8px;padding-top:7px;border-top:1px solid rgba(255,255,255,.12);flex-wrap:wrap}
.cb-grid-rank{background:rgba(59,130,246,.28);border:1px solid rgba(96,165,250,.5);
  border-radius:6px;padding:1px 7px;font-weight:700;color:#bfdbfe}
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
    if df is None or df.empty:
        return pd.DataFrame(), []
    d = calculate_xwoba_xba_df(df.copy(), _model)
    d = add_blasts_to_df(d)
    player_col = "Player Name" if "Player Name" in d.columns else d.columns[-1]
    cond_col = (
        "スイング条件"
        if "スイング条件" in d.columns
        else ("スイング条件_str" if "スイング条件_str" in d.columns else None)
    )
    day_str = d["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    day = pd.to_datetime(day_str, errors="coerce")
    out = pd.DataFrame(
        {"player": d[player_col].astype(str), "Day": day, "DayStr": day_str}
    )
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
    out = out[
        out["player"].notna()
        & (out["player"] != "nan")
        & (~out["player"].astype(str).str.contains("練習", na=False))
    ]
    return out, metrics


def _hit_rate_series(df, col):
    return upper_hit_series(
        pd.DataFrame({"_upper": df[col], "_zoneY": df["_zoneY"]})
    )


def _calc_percentile_rank(player_means_series, player, smaller=False):
    s = player_means_series.dropna()
    if s.empty or player not in s.index:
        return None, None
    val = float(s.loc[player])
    n = len(s)
    rank = int((s < val).sum()) + 1 if smaller else int((s > val).sum()) + 1
    top_pct = (rank / n) * 100.0
    return rank, top_pct


def _score_value_by_color_rule(val, mode):
    if val is None or pd.isna(val):
        return 0.0
    v = float(val)
    if mode == "bat_speed":
        score = (v - 95.0) / (125.0 - 95.0) * 10.0
    elif mode == "swing_time":
        score = (0.20 - v) / (0.20 - 0.12) * 10.0
    elif mode == "upper":
        score = (v - 0.20) / (0.80 - 0.20) * 10.0
    elif mode == "exit_velo":
        score = (v - 120.0) / (160.0 - 120.0) * 10.0
    elif mode == "squared_up":
        # 35%以下で0点、90%以上で10点
        score = (v - 35.0) / (90.0 - 35.0) * 10.0
    elif mode == "launch_angle":
        score = v / 13.0 * 10.0 if v <= 13.0 else (24.0 - v) / (24.0 - 13.0) * 10.0
    elif mode == "power":
        score = (v - 2.5) / (5.0 - 2.5) * 10.0
    else:
        score = 5.0
    return round(float(np.clip(score, 0.0, 10.0)), 1)


def _calc_hex_scores_for_player(df_all, player_col, player):
    labels, scores = [], []
    for key, label, mode in OV_HEX_SPECS:
        col = _resolve_col(df_all.columns, key)
        if col is None:
            val = np.nan
        elif mode == "upper":
            p_df = df_all[df_all[player_col] == player]
            zy = (
                pd.to_numeric(p_df["StrikeZoneY"], errors="coerce")
                if "StrikeZoneY" in p_df.columns
                else pd.Series(np.nan, index=p_df.index)
            )
            val = upper_hit_series(
                pd.DataFrame({"_upper": _to_num(p_df[col]), "_zoneY": zy})
            ).mean()
        else:
            p_df = df_all[df_all[player_col] == player]
            val = _to_num(p_df[col]).mean()
        labels.append(label)
        scores.append(_score_value_by_color_rule(val, mode))
    return labels, scores


def _build_mini_hex_fig(
    labels, scores, line_color="#dc2626", fill_color="rgba(220,38,38,0.28)", height=220
):
    theta = labels + [labels[0]]
    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=scores + [scores[0]],
            theta=theta,
            mode="lines+markers",
            line=dict(color=line_color, width=3.5),
            marker=dict(size=6, color=line_color),
            fill="toself",
            fillcolor=fill_color,
            showlegend=False,
        )
    )
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True, range=[0, 10], tickvals=[0, 5, 10], tickfont=dict(size=8)
            ),
            angularaxis=dict(tickfont=dict(size=10, color="#fff")),
            bgcolor="rgba(15, 23, 42, 0.55)",
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=32, r=32, t=22, b=22),
    )
    return fig


def _get_dev_sheet_for_player(player):
    if not player:
        return None
    if player in DEVELOPMENT_SHEETS:
        return DEVELOPMENT_SHEETS[player]
    m = re.match(r"^(#\d+)\b", str(player).strip())
    if m:
        prefix = m.group(1) + " "
        for k, v in DEVELOPMENT_SHEETS.items():
            if k.startswith(prefix):
                return v
    return None


def _calc_dev_sheet_current(metric_key, player, me_practice_df, game_df):
    if not metric_key:
        return "数値なし", False
    if metric_key == "practice_upper_avg":
        if me_practice_df is not None and not me_practice_df.empty:
            up_col = _resolve_col(me_practice_df.columns, "アッパースイング度")
            if up_col:
                vals = _to_num(me_practice_df[up_col]).dropna()
                if not vals.empty:
                    return f"{vals.mean():.1f}°", True
        return "数値なし", False
    if metric_key == "practice_ev_max":
        if me_practice_df is not None and not me_practice_df.empty:
            ev_col = _resolve_col(me_practice_df.columns, "打球速度")
            if ev_col:
                vals = _to_num(me_practice_df[ev_col]).dropna()
                if not vals.empty:
                    return f"{vals.max():.1f}km/h", True
        return "数値なし", False
    if metric_key in ("game_bat_speed_avg", "game_01s_bat_speed_avg"):
        if game_df is not None and not game_df.empty:
            g_pcol = "Player Name" if "Player Name" in game_df.columns else game_df.columns[-1]
            p_game = game_df[game_df[g_pcol].apply(lambda x: _is_login_player(x, player))].copy()
            if not p_game.empty:
                bat_col = _resolve_col(p_game.columns, "バットスピード")
                if bat_col:
                    if metric_key == "game_01s_bat_speed_avg" and len(p_game.columns) >= 3:
                        strike_col = p_game.columns[2]
                        s_vals = pd.to_numeric(p_game[strike_col], errors="coerce")
                        p_game = p_game[s_vals != 2]
                    vals = _to_num(p_game[bat_col]).dropna()
                    if not vals.empty:
                        return f"{vals.mean():.1f}km/h", True
        return "数値なし", False
    return "数値なし", False


def _render_dev_sheet_html(player, me_practice_df, game_df):
    sheet = _get_dev_sheet_for_player(player)
    if not sheet:
        return (
            "<div class='ov-dev-card'>"
            "<div class='ov-dev-title'>📋 育成シート</div>"
            "<div style='font-size:.85rem;color:#94a3b8;padding:12px 4px;'>この選手の育成シートは未登録です。</div>"
            "</div>"
        )
    rows_html = []
    for cat, items in sheet:
        goal_lines = []
        cur_lines = []
        for goal_txt, metric_key in items:
            cur_txt, has_val = _calc_dev_sheet_current(metric_key, player, me_practice_df, game_df)
            cur_cls = "ov-dev-cur-val" if has_val else "ov-dev-cur-na"
            goal_lines.append(f"<div class='ov-dev-item'>{_esc(goal_txt)}</div>")
            cur_lines.append(f"<div class='ov-dev-item {cur_cls}'>{_esc(cur_txt)}</div>")
        rows_html.append(
            "<tr>"
            f"<td><span class='ov-dev-cat'>{_esc(cat)}</span>{''.join(goal_lines)}</td>"
            f"<td><div style='height:19px;'></div>{''.join(cur_lines)}</td>"
            "</tr>"
        )
    return (
        "<div class='ov-dev-card'>"
        "<div class='ov-dev-title'>📋 育成シート</div>"
        "<table class='ov-dev-table'>"
        "<thead><tr><th style='width:72%'>目標</th><th style='width:28%'>現状</th></tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )


def _render_hex_radar(cur_all, metrics, player, me_practice_df=None, game_df=None):
    labels, player_scores, team_scores = [], [], []
    players_in_period = cur_all["player"].dropna().unique().tolist()
    all_totals = {p: 0.0 for p in players_in_period}
    for key, label, mode in OV_HEX_SPECS:
        col = _resolve_col(metrics, key)
        if col is None:
            p_means = pd.Series(dtype=float)
        elif mode == "upper":
            p_means = _hit_rate_series(cur_all, col).groupby(cur_all["player"]).mean()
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
        tier_cls, line_color, fill_color = (
            "ov-hex-red",
            "#dc2626",
            "rgba(220, 38, 38, 0.28)",
        )
    elif my_total <= q33:
        tier_cls, line_color, fill_color = (
            "ov-hex-blue",
            "#2563eb",
            "rgba(37, 99, 235, 0.28)",
        )
    else:
        tier_cls, line_color, fill_color = (
            "ov-hex-white",
            "#f8fafc",
            "rgba(248, 250, 252, 0.22)",
        )
    is_elite = tier_cls == "ov-hex-red"
    elite_badge = "<span class='ov-elite'>🔥 TOP 33% 好成績</span>" if is_elite else ""
    col_dev, col_radar, col_photo = st.columns([1.25, 1.35, 0.95])
    with col_dev:
        st.markdown(
            _render_dev_sheet_html(player, me_practice_df, game_df),
            unsafe_allow_html=True,
        )
    with col_radar, st.container(key="hex_elite" if is_elite else "hex_normal"):
        st.markdown(
            f"<div class='ov-hex-banner {tier_cls}'>{elite_badge}"
            f"🕸️ 6項目能力図（0〜10点評価） ／ 合計 <b>{my_total:.1f} / 60.0</b>"
            f"</div>",
            unsafe_allow_html=True,
        )
        theta = labels + [labels[0]]
        fig = go.Figure()
        fig.add_trace(
            go.Scatterpolar(
                r=team_scores + [team_scores[0]],
                theta=theta,
                name="Team Average（薄線）",
                mode="lines+markers",
                line=dict(color="rgba(180, 190, 210, 0.55)", width=1.5, dash="dot"),
                marker=dict(size=5, color="rgba(180, 190, 210, 0.7)"),
                fill="toself",
                fillcolor="rgba(180, 190, 210, 0.08)",
            )
        )
        fig.add_trace(
            go.Scatterpolar(
                r=player_scores + [player_scores[0]],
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
            paper_bgcolor="rgba(0,0,0,0)",
            height=396,
            margin=dict(l=40, r=40, t=24, b=20),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5
            ),
        )
        st.plotly_chart(
            fig, use_container_width=True, config={"displayModeBar": False}
        )
    with col_photo:
        photo_url = _get_player_photo_url(player)
        hand = PLAYER_HANDS.get(player, "-")
        uri = _fetch_photo_data_uri(photo_url) if photo_url else ""
        media_html = (
            f"<img src='{uri}' alt='{_esc(player)}' />"
            if uri
            else "<div class='ov-photo-empty'>この選手の写真は未登録です</div>"
        )
        st.markdown(
            f"<div class='ov-photo-card{' elite' if is_elite else ''}'>"
            f"{media_html}"
            f"<div class='ov-photo-cap'>{_esc(player)}（{hand}打）</div>"
            f"</div>",
            unsafe_allow_html=True,
        )


def _spark_measured_days(me_df, all_df, col, color="#4a90d9", height=155):
    me_valid = me_df.dropna(subset=[col]).copy()
    if me_valid.empty:
        return None
    me_daily = me_valid.groupby("DayStr")[col].mean().sort_index()
    days = me_daily.index.tolist()
    month_labels = [
        pd.to_datetime(d).strftime("%m月")
        if pd.notna(pd.to_datetime(d, errors="coerce"))
        else d
        for d in days
    ]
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
            name="Team Average",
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
        xaxis=dict(
            type="category",
            showgrid=False,
            tickmode="array",
            tickvals=days,
            ticktext=month_labels,
        ),
        yaxis=dict(showgrid=True, gridcolor="rgba(150,150,150,.2)"),
    )
    return fig


def render_player_overview(db_df, model, player, db_game=None):
    data, metrics = prepare_overview_data(db_df, model)
    if data.empty or not metrics:
        st.info("集計できる指標データがありません。")
        return
    st.markdown(HOME_CSS + OV_CSS, unsafe_allow_html=True)
    conds = sorted(data["cond"].unique().tolist())
    if "ov_conds" not in st.session_state:
        st.session_state["ov_conds"] = conds
    if "ov_period" not in st.session_state:
        st.session_state["ov_period"] = "最新30日分"
    if "ov_open_metric" not in st.session_state:
        st.session_state["ov_open_metric"] = None
    pop_col, info_col = st.columns([1.4, 5.6])
    with pop_col:
        with st.popover("🎛️ 期間・打撃条件"):
            period = st.selectbox("📅 期間", PERIODS, key="ov_period")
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
    cur_all = latest_days(base, "player", PERIOD_DAYS[period], day_col="Day").copy()
    # 指定範囲内のミート力(平均%)を参照して選手ごとに Blasts を再計算
    meat_col_ov = _resolve_col(cur_all.columns, "ミート力")
    bat_col_ov = _resolve_col(cur_all.columns, "バットスピード")
    if meat_col_ov and bat_col_ov:
        blasts_vals = pd.Series(np.nan, index=cur_all.index, dtype=float)
        for p_name, grp in cur_all.groupby("player"):
            blasts_vals.loc[grp.index] = compute_blasts_series(
                grp, meat_col=meat_col_ov, bat_col=bat_col_ov
            )
        cur_all[BLASTS_COL] = blasts_vals
        if BLASTS_COL not in metrics and blasts_vals.dropna().any():
            metrics.append(BLASTS_COL)
    me = cur_all[cur_all["player"] == player]
    if me.empty:
        st.warning(
            f"{player} の {period} のデータがありません。期間を広げてみてください。"
        )
        return
    info_col.caption(
        f"**{player}** ／ 期間: **{period}**（{me['Day'].min():%Y-%m-%d}〜{me['Day'].max():%Y-%m-%d}） ／ "
        f"条件: {', '.join(sel_conds)} ／ n={len(me)}"
    )
    _render_hex_radar(cur_all, metrics, player, me_practice_df=me, game_df=db_game)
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
                    f"<span class='ov-rank'>Rank {rank}/{player_hit_means.count()}・上位{top_pct:.0f}%</span>"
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
                    f"<span class='ov-rank'>Rank {rank}/{player_means_df[col].count()}・上位{top_pct:.0f}%</span>"
                    if rank is not None
                    else ""
                )
                sub1 = f"{'最速' if smaller else '最高'} <b>{best:.{digits}f} {unit}</b> ／ n={n}"
                sub2 = (
                    f"Team Average {t_avg:.{digits}f} {rank_txt} "
                    f"<span class='{cls}'>{'▲' if d > 0 else '▼'} {d:+.{digits}f}</span>"
                )
            st.markdown(
                f"<div class='hm-card hm-top'><div class='hm-title'>{_esc(label)}（Average）</div>"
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
                unit_suffix = "%" if "ミート力" in name else ""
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
                    f"範囲 {vals.min():.{dg}f}{unit_suffix} 〜 {vals.max():.{dg}f}{unit_suffix}"
                    if nb
                    else f"{'最速' if smaller else '最高'} {(vals.min() if smaller else vals.max()):.{dg}f}{unit_suffix}"
                )
                rank, top_pct = _calc_percentile_rank(
                    player_means_df[name], player, smaller=smaller
                )
                rank_txt = (
                    f"（Rank {rank}/{player_means_df[name].count()}・上位{top_pct:.0f}%）"
                    if rank is not None
                    else ""
                )
                is_open = st.session_state["ov_open_metric"] == name
                st.markdown(
                    f"<div class='ov-tile' {style}><div class='ov-tname'>{_esc(name)}</div>"
                    f"<div class='ov-tval'>{avg:.{dg}f}{unit_suffix}</div><div class='ov-tsub'>{ext}</div>"
                    f"<div class='ov-tsub'>Team Average {team_means[name]:.{dg}f}{unit_suffix} {rank_txt} ／ n={n}</div></div>",
                    unsafe_allow_html=True,
                )
                btn_label = "▲ 推移グラフを閉じる" if is_open else "▼ 推移グラフを表示"
                if st.button(
                    btn_label, key=f"ov_toggle_{name}", use_container_width=True
                ):
                    st.session_state["ov_open_metric"] = None if is_open else name
                    st.rerun()
        open_in_row = [
            name for name in row_items if st.session_state["ov_open_metric"] == name
        ]
        if open_in_row:
            open_name = open_in_row[0]
            st.markdown(
                f"<div class='ov-detail-box'><b>📈 {_esc(open_name)} 推移グラフ（本人 vs Team Average）</b></div>",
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
            unit_suffix = "%" if "ミート力" in name else ""
            nb = any(k in name for k in OV_NO_BEST)
            smaller = _is_smaller_better(name)
            best = np.nan if nb else (vals.min() if smaller else vals.max())
            rank, top_pct = _calc_percentile_rank(
                player_means_df[name], player, smaller=smaller
            )
            rows.append(
                {
                    "指標": name,
                    "Average": f"{vals.mean():.{dg}f}{unit_suffix}",
                    "Best": "-" if nb else f"{best:.{dg}f}{unit_suffix}",
                    "Team Average": f"{team_means[name]:.{dg}f}{unit_suffix}",
                    "Rank": f"{rank}/{player_means_df[name].count()}（上位{top_pct:.0f}%）"
                    if rank is not None
                    else "-",
                    "n": len(vals),
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def _prepare_player_course_df(db_df, model, player_col, selected_player):
    cond_col = (
        "スイング条件" if "スイング条件" in db_df.columns else "スイング条件_str"
    )
    df_copy = db_df.copy()
    df_copy["_orig_idx"] = df_copy.index
    df_copy[cond_col] = df_copy[cond_col].fillna("未設定").astype(str).str.strip()
    all_possible_conds = sorted(df_copy[cond_col].unique().tolist())
    pdf = df_copy[df_copy[player_col] == selected_player].copy()
    if pdf.empty:
        return cond_col, all_possible_conds, pdf, df_copy
    pdf = calculate_xwoba_xba_df(pdf, model)
    pdf["Date_Only_Str"] = (
        pdf["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    )
    pdf["Date_Only"] = pd.to_datetime(pdf["Date_Only_Str"], errors="coerce").dt.date
    all_df = calculate_xwoba_xba_df(df_copy, model)
    all_df["Date_Only_Str"] = (
        all_df["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    )
    all_df["Date_Only"] = pd.to_datetime(
        all_df["Date_Only_Str"], errors="coerce"
    ).dt.date
    return cond_col, all_possible_conds, pdf, all_df


def _get_valid_metrics(pdf):
    keywords = [
        "ミート力",
        BLASTS_COL,
        "加速",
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
    excluded = set(COURSE_EXCLUDED_METRICS) | set(OV_EXCLUDED_METRICS)
    valid_metrics = [
        c
        for c in pdf.columns
        if any(k in str(c) for k in keywords)
        and not _is_pitch_speed(c)
        and not any(ex in str(c) for ex in excluded)
    ]
    valid_metrics = [
        c
        for c in valid_metrics
        if pd.to_numeric(pdf[c], errors="coerce").dropna().any()
    ]
    priority = [
        "xwOBA",
        "xBA",
        BLASTS_COL,
        "バットスピード (km/h)",
        "スイング時間 (秒)",
        "アッパースイング度 (°)",
    ]
    return [m for m in priority if m in valid_metrics] + [
        m for m in valid_metrics if m not in priority
    ]


def _extract_metric_series(vdf, metric_name):
    if metric_name == BLASTS_COL:
        meat_col = _resolve_col(vdf.columns, "ミート力") or SQUARED_UP
        return compute_blasts_series(vdf, meat_col=meat_col)
    if "手の最大スピード" in metric_name and "バットスピード (km/h)" in vdf.columns:
        return pd.to_numeric(
            vdf["バットスピード (km/h)"], errors="coerce"
        ) / pd.to_numeric(vdf[metric_name], errors="coerce")
    return pd.to_numeric(vdf[metric_name], errors="coerce")


def _compute_team_rank_info(
    all_vdf, player_col, selected_player, metric_name, player_avg
):
    if (
        all_vdf is None
        or all_vdf.empty
        or metric_name not in all_vdf.columns
        or pd.isna(player_avg)
    ):
        return None, None, None
    tmp = all_vdf.copy()
    if metric_name == BLASTS_COL:
        meat_col = _resolve_col(tmp.columns, "ミート力") or SQUARED_UP
        bat_col = _resolve_col(tmp.columns, "バットスピード")
        b_series = pd.Series(np.nan, index=tmp.index, dtype=float)
        if bat_col:
            for _, grp in tmp.groupby(player_col):
                b_series.loc[grp.index] = compute_blasts_series(
                    grp, meat_col=meat_col, bat_col=bat_col
                )
        tmp["_mval"] = b_series
    else:
        tmp["_mval"] = _extract_metric_series(tmp, metric_name)
    tmp = tmp.dropna(subset=["_mval"])
    if tmp.empty:
        return None, None, None
    p_means = tmp.groupby(player_col)["_mval"].mean().dropna()
    if p_means.empty:
        return None, None, None
    team_avg = float(p_means.mean())
    smaller = _is_smaller_better(metric_name)
    if selected_player in p_means.index:
        val = float(p_means.loc[selected_player])
        rank = (
            int((p_means < val).sum()) + 1
            if smaller
            else int((p_means > val).sum()) + 1
        )
    else:
        rank = (
            int((p_means < player_avg).sum()) + 1
            if smaller
            else int((p_means > player_avg).sum()) + 1
        )
    return team_avg, rank, int(len(p_means))


def _build_zone_heatmap_fig(vdf, metric_name, vals_series, height=440, font_size=15):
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
    work = vdf.copy()
    work["_mval"] = vals_series
    work["StrikeZoneX"] = pd.to_numeric(work["StrikeZoneX"], errors="coerce")
    work["StrikeZoneY"] = pd.to_numeric(work["StrikeZoneY"], errors="coerce")
    for _, row in work.dropna(
        subset=["StrikeZoneX", "StrikeZoneY", "_mval"]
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
        val = float(row["_mval"])
        grid_val[r, c] += val
        grid_count[r, c] += 1
        if val > grid_max[r, c]:
            grid_max[r, c] = val
        if val < grid_min[r, c]:
            grid_min[r, c] = val
    display_grid = np.where(grid_count > 0, grid_val / grid_count, 0)
    fmt = ".3f" if any(k in metric_name for k in OV_DIGITS3) else ".1f"
    for r in range(5):
        for c in range(5):
            x0, x1 = z_x_start + c * grid_side, z_x_start + (c + 1) * grid_side
            y0, y1 = (
                z_y_start + (4 - r) * grid_side,
                z_y_start + (5 - r) * grid_side,
            )
            val_h = display_grid[r, c]
            color, f_color = get_color(
                val_h, metric_name, row_idx=max(0, min(2, r - 1))
            )
            fig_heat.add_shape(
                type="rect",
                x0=x0,
                x1=x1,
                y0=y0,
                y1=y1,
                fillcolor=color,
                line=dict(color="#222", width=1.2),
            )
            if grid_count[r, c] > 0:
                v_max, v_min, v_cnt = (
                    grid_max[r, c],
                    grid_min[r, c],
                    int(grid_count[r, c]),
                )
                txt = f"{val_h:{fmt}}"
                if "xwOBA" in metric_name or "xBA" in metric_name:
                    txt = txt.replace("0.", ".")
                fig_heat.add_annotation(
                    x=(x0 + x1) / 2,
                    y=(y0 + y1) / 2,
                    text=txt,
                    showarrow=False,
                    font=dict(
                        size=11 if len(txt) >= 5 else font_size,
                        color=f_color,
                        weight="bold",
                    ),
                )
                hover_label = (
                    f"Average: {val_h:{fmt}}<br>最大: {v_max:{fmt}}<br>"
                    f"最小: {v_min:{fmt}}<br>n={v_cnt}"
                )
                fig_heat.add_trace(
                    go.Scatter(
                        x=[(x0 + x1) / 2],
                        y=[(y0 + y1) / 2],
                        text=[hover_label],
                        hoverinfo="text",
                        mode="markers",
                        marker=dict(color="rgba(0,0,0,0)", size=24),
                        showlegend=False,
                    )
                )
    fig_heat.add_shape(
        type="rect",
        x0=z_x_start + grid_side,
        x1=z_x_start + 4 * grid_side,
        y0=z_y_start + grid_side,
        y1=z_y_start + 4 * grid_side,
        line=dict(color="red", width=3.5),
        layer="above",
    )
    fig_heat.update_layout(
        height=height,
        xaxis=dict(range=[-305, 305], visible=False),
        yaxis=dict(range=[10, 480], visible=False),
        margin=dict(l=0, r=0, t=2, b=0),
    )
    return fig_heat


def _build_impact_point_fig(vdf, metric_name, vals_series, hand):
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
    work = vdf.copy()
    work["_mval"] = vals_series
    work["StrikeZoneX"] = pd.to_numeric(work["StrikeZoneX"], errors="coerce")
    work["StrikeZoneY"] = pd.to_numeric(work["StrikeZoneY"], errors="coerce")
    for _, row in work.dropna(
        subset=["StrikeZoneX", "StrikeZoneY", "_mval"]
    ).iterrows():
        r_pt = (
            0
            if row["StrikeZoneY"] > SZ_Y_TH2
            else 1
            if row["StrikeZoneY"] > SZ_Y_TH1
            else 2
        )
        dot_color, _ = get_color(row["_mval"], metric_name, row_idx=r_pt)
        hover_txt = (
            f"日時: {row.get('DateTime', '')}<br>"
            f"X: {row['StrikeZoneX']:.1f} / Y: {row['StrikeZoneY']:.1f}<br>"
            f"{metric_name}: {row['_mval']:.3f}"
        )
        fig_point.add_trace(
            go.Scatter(
                x=[row["StrikeZoneX"]],
                y=[row["StrikeZoneY"]],
                text=[hover_txt],
                hoverinfo="text",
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
        height=720,
        xaxis=dict(range=[-130, 130], visible=False),
        yaxis=dict(range=[-20, 230], visible=False),
        margin=dict(l=0, r=0, t=10, b=0),
    )
    return fig_point


def render_player_course_grid(
    db_df, model, player_col, selected_player, is_admin=False
):
    st.markdown(OV_CSS, unsafe_allow_html=True)
    cond_col, all_possible_conds, pdf, all_df = _prepare_player_course_df(
        db_df, model, player_col, selected_player
    )
    if pdf.empty:
        st.warning("対象選手のデータがありません。")
        return
    valid_dates = pdf["Date_Only"].dropna()
    min_date = min(valid_dates) if not valid_dates.empty else datetime.date(2024, 1, 1)
    max_date = max(valid_dates) if not valid_dates.empty else datetime.date.today()
    pop_col, info_col = st.columns([1.6, 5.4])
    with pop_col:
        with st.popover("🎛️ 期間・打撃条件"):
            period = st.selectbox(
                "📅 期間",
                PERIODS + ["日付を指定"],
                index=1,
                key="period_range_course_grid",
            )
            date_range = None
            if period == "日付を指定":
                date_range = st.date_input(
                    "分析期間", value=(min_date, max_date), key="range_course_grid"
                )
            sel_conds = st.multiselect(
                "打撃条件 (U列)",
                all_possible_conds,
                default=all_possible_conds,
                key="cond_course_grid",
            )
    mask = pdf[cond_col].isin(sel_conds)
    all_mask = all_df[cond_col].isin(sel_conds)
    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
        mask &= (pdf["Date_Only"] >= date_range[0]) & (
            pdf["Date_Only"] <= date_range[1]
        )
        all_mask &= (all_df["Date_Only"] >= date_range[0]) & (
            all_df["Date_Only"] <= date_range[1]
        )
    n_days = PERIOD_DAYS.get(period)
    vdf = latest_days(pdf[mask], player_col, n_days).copy()
    all_vdf = latest_days(all_df[all_mask], player_col, n_days).copy()
    if not vdf.empty:
        vdf = add_blasts_to_df(vdf)
    rng_txt = period
    if not vdf.empty:
        rng_txt += f"（{vdf['Date_Only'].min()}〜{vdf['Date_Only'].max()}）"
    cond_txt = ", ".join(sel_conds) if sel_conds else "未選択"
    info_col.caption(f"期間: {rng_txt} ／ 条件: {cond_txt} ／ n={len(vdf)}")
    metrics_list = _get_valid_metrics(vdf) if not vdf.empty else []
    metric_summaries = []
    for m_name in metrics_list:
        vals = _extract_metric_series(vdf, m_name)
        valid = vals.dropna()
        if valid.empty:
            continue
        is_time = "時間" in m_name
        avg_val = float(valid.mean())
        best_val = float(valid.min() if is_time else valid.max())
        best_lbl = "MIN" if is_time else "MAX"
        fmt_str = ".3f" if any(k in m_name for k in OV_DIGITS3) else ".1f"
        team_avg, rank, total_players = _compute_team_rank_info(
            all_vdf, player_col, selected_player, m_name, avg_val
        )
        metric_summaries.append(
            {
                "name": m_name,
                "vals": vals,
                "count": int(len(valid)),
                "avg": avg_val,
                "best": best_val,
                "best_lbl": best_lbl,
                "fmt": fmt_str,
                "team_avg": team_avg,
                "rank": rank,
                "total_players": total_players,
            }
        )
    hand = PLAYER_HANDS.get(selected_player, "右")
    photo_url = _get_player_photo_url(selected_player)
    uri = _fetch_photo_data_uri(photo_url) if photo_url else ""
    xba_vals = (
        pd.to_numeric(vdf["xBA"], errors="coerce").dropna()
        if not vdf.empty and "xBA" in vdf.columns
        else pd.Series(dtype=float)
    )
    if not xba_vals.empty:
        xba_avg = float(xba_vals.mean())
        xba_avg_txt = f"{xba_avg:.3f}"
        xba_max_txt = f"{xba_vals.max():.3f}"
        xba_cnt_txt = f"n={len(xba_vals)}"
        xba_team_avg, xba_rank, xba_total = _compute_team_rank_info(
            all_vdf, player_col, selected_player, "xBA", xba_avg
        )
        xba_team_txt = f"{xba_team_avg:.3f}" if xba_team_avg is not None else "-"
        xba_rank_txt = f"{xba_rank}/{xba_total}" if xba_rank is not None else "-"
    else:
        xba_avg_txt, xba_max_txt, xba_cnt_txt = "-", "-", "n=0"
        xba_team_txt, xba_rank_txt = "-", "-"
    best_rank_item = None
    for item in metric_summaries:
        if item["rank"] is not None:
            if best_rank_item is None or (item["rank"], -item["count"]) < (
                best_rank_item["rank"],
                -best_rank_item["count"],
            ):
                best_rank_item = item
    top_img_col, top_info_col = st.columns([1.0, 2.4])
    with top_img_col:
        img_html = (
            f"<img src='{uri}' alt='{_esc(selected_player)}' class='cb-hero-photo' />"
            if uri
            else "<div class='cb-hero-empty'>写真未登録</div>"
        )
        st.markdown(
            f"<div class='cb-hero-card'>{img_html}"
            f"<div style='margin-top:8px;color:#fff;font-weight:800;text-align:center;'>"
            f"{_esc(selected_player)}（{hand}打）</div></div>",
            unsafe_allow_html=True,
        )
    with top_info_col:
        st.markdown(
            f"<div class='cb-xba-box'>"
            f"<div style='font-size:.95rem;font-weight:700;opacity:.92;'>🎯 期待打率（xBA）</div>"
            f"<div class='cb-xba-top'>"
            f"<div class='cb-xba-val'>{xba_avg_txt}</div>"
            f"<div class='cb-xba-meta'>"
            f"<span class='cb-xba-chip'>Rank: <b>{_esc(xba_rank_txt)}</b></span>"
            f"<span class='cb-xba-chip'>Team Average: <b>{_esc(xba_team_txt)}</b></span>"
            f"<span class='cb-xba-chip'>MAX: <b>{_esc(xba_max_txt)}</b></span>"
            f"<span class='cb-xba-chip'><b>{_esc(xba_cnt_txt)}</b></span>"
            f"</div>"
            f"</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        if best_rank_item is not None:
            br_val_txt = f"{best_rank_item['avg']:{best_rank_item['fmt']}}"
            br_team_txt = (
                f"{best_rank_item['team_avg']:{best_rank_item['fmt']}}"
                if best_rank_item["team_avg"] is not None
                else "-"
            )
            st.markdown(
                f"<div class='cb-best-rank-card'>"
                f"<div style='font-size:.92rem;font-weight:700;opacity:.92;'>🏅 チーム内最高Rankの指標</div>"
                f"<div>"
                f"<span class='cb-best-rank-badge'>"
                f"Team Rank {best_rank_item['rank']}/{best_rank_item['total_players']}"
                f"</span>"
                f"<div style='font-size:1.35rem;font-weight:900;margin-top:10px;'>"
                f"{_esc(best_rank_item['name'])}</div>"
                f"</div>"
                f"<div style='font-size:.9rem;opacity:.9;'>"
                f"Average <b>{_esc(br_val_txt)}</b> ／ Team Average <b>{_esc(br_team_txt)}</b>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<div class='cb-best-rank-card'>"
                "<div style='font-size:.92rem;font-weight:700;opacity:.92;'>🏅 チーム内最高Rankの指標</div>"
                "<div style='font-size:.9rem;opacity:.85;'>Rankデータがありません</div>"
                "</div>",
                unsafe_allow_html=True,
            )
    if vdf.empty:
        st.warning("⚠️ 一致するデータがありません。")
        return
    st.subheader("Index")
    cols_per_row = 3
    for i in range(0, len(metric_summaries), cols_per_row):
        row_items = metric_summaries[i : i + cols_per_row]
        row_cols = st.columns(cols_per_row, gap="medium")
        for col_ui, item in zip(row_cols, row_items):
            m_name = item["name"]
            fmt_str = item["fmt"]
            unit_suffix = "%" if "ミート力" in m_name else ""
            avg_txt = f"{item['avg']:{fmt_str}}{unit_suffix}"
            best_txt = f"{item['best']:{fmt_str}}{unit_suffix}"
            team_txt = (
                f"{item['team_avg']:{fmt_str}}{unit_suffix}"
                if item["team_avg"] is not None
                else "-"
            )
            rank_txt = (
                f"{item['rank']}/{item['total_players']}"
                if item["rank"] is not None
                else "-"
            )
            with col_ui:
                st.markdown(
                    f"<div class='cb-grid-head'>"
                    f"<div class='cb-grid-top'>"
                    f"<span class='cb-grid-title'>{_esc(m_name)}</span>"
                    f"<span class='cb-grid-avg'>Average {_esc(avg_txt)}</span>"
                    f"</div>"
                    f"<div class='cb-grid-stats'>"
                    f"<span>{item['best_lbl']} <b>{_esc(best_txt)}</b></span>"
                    f"<span>n=<b>{item['count']}</b></span>"
                    f"<span>Team Average <b>{_esc(team_txt)}</b></span>"
                    f"<span class='cb-grid-rank'>Rank {_esc(rank_txt)}</span>"
                    f"</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                fig_h = _build_zone_heatmap_fig(
                    vdf, m_name, item["vals"], height=440, font_size=15
                )
                st.plotly_chart(
                    fig_h,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=f"cb_heat_{m_name}",
                )
    st.markdown("---")
    st.subheader("📍 打撃位置プロット（インパクトポイント）")
    point_metric = "xwOBA" if "xwOBA" in metrics_list else metrics_list[0]
    point_vals = _extract_metric_series(vdf, point_metric)
    st.caption(f"色基準: {point_metric} ／ {hand}打者視点")
    fig_pt = _build_impact_point_fig(vdf, point_metric, point_vals, hand)
    st.plotly_chart(
        fig_pt, use_container_width=True, config={"displayModeBar": False}
    )
    if is_admin:
        with st.expander("🛠️ 【管理者専用】打撃データの削除（異常プロットの除外）"):
            st.caption("選択した打球データをGitHub上の data.csv から完全に削除します。")
            del_work = vdf.copy()
            del_work["StrikeZoneX"] = pd.to_numeric(
                del_work["StrikeZoneX"], errors="coerce"
            )
            del_work["StrikeZoneY"] = pd.to_numeric(
                del_work["StrikeZoneY"], errors="coerce"
            )
            del_work["_pval"] = point_vals
            del_work = del_work.dropna(subset=["StrikeZoneX", "StrikeZoneY"])
            if del_work.empty:
                st.info("削除対象にできる打球データがありません。")
            else:
                options_map = {}
                for _, row in del_work.iterrows():
                    dt_str = str(row.get("DateTime", ""))
                    cond_str = str(row.get(cond_col, ""))
                    x_val = float(row["StrikeZoneX"])
                    y_val = float(row["StrikeZoneY"])
                    pv = f"{row['_pval']:.3f}" if pd.notna(row["_pval"]) else "-"
                    label = f"{dt_str} | {cond_str} | X:{x_val:.1f}, Y:{y_val:.1f} | {point_metric}:{pv}"
                    options_map[label] = (
                        dt_str,
                        str(row.get(player_col, "")),
                        str(row.get("StrikeZoneX", "")),
                        str(row.get("StrikeZoneY", "")),
                    )
                selected_to_del = st.multiselect(
                    "削除する打球データを選択",
                    list(options_map.keys()),
                    key="admin_del_impact_points",
                )
                if selected_to_del and st.button(
                    f"選択した {len(selected_to_del)} 件を完全に削除する",
                    type="primary",
                    key="admin_del_impact_btn",
                ):
                    with st.spinner("GitHubから削除中..."):
                        full_df = load_data_from_github(GITHUB_FILE_PATH)
                        if full_df.empty:
                            st.error("元データの読み込みに失敗しました。")
                        else:
                            full_pcol = (
                                "Player Name"
                                if "Player Name" in full_df.columns
                                else full_df.columns[-1]
                            )
                            keep_mask = pd.Series(True, index=full_df.index)
                            for lbl in selected_to_del:
                                dt_t, pl_t, sx_t, sy_t = options_map[lbl]
                                match_m = (
                                    (full_df["DateTime"].astype(str) == dt_t)
                                    & (full_df[full_pcol].astype(str) == pl_t)
                                    & (
                                        pd.to_numeric(
                                            full_df["StrikeZoneX"], errors="coerce"
                                        ).round(1)
                                        == round(float(sx_t), 1)
                                    )
                                    & (
                                        pd.to_numeric(
                                            full_df["StrikeZoneY"], errors="coerce"
                                        ).round(1)
                                        == round(float(sy_t), 1)
                                    )
                                )
                                keep_mask &= ~match_m
                            removed_count = int((~keep_mask).sum())
                            updated_df = full_df[keep_mask].copy()
                            ok, msg = save_to_github(updated_df, GITHUB_FILE_PATH)
                            if ok:
                                st.success(
                                    f"✅ {removed_count} 件の打球データを削除しました。"
                                )
                                st.cache_data.clear()
                                st.rerun()
                            else:
                                st.error(f"❌ 削除に失敗しました: {msg}")


def render_player_angle_speed_tab(db_df, model, player_col, selected_player):
    cond_col, all_possible_conds, pdf, _ = _prepare_player_course_df(
        db_df, model, player_col, selected_player
    )
    if pdf.empty:
        st.warning("対象選手のデータがありません。")
        return
    valid_dates = pdf["Date_Only"].dropna()
    min_date = min(valid_dates) if not valid_dates.empty else datetime.date(2024, 1, 1)
    max_date = max(valid_dates) if not valid_dates.empty else datetime.date.today()
    c1, c2 = st.columns([2, 3])
    with c1:
        with st.popover("🎛️ 期間・打撃条件"):
            period = st.selectbox(
                "📅 期間",
                PERIODS + ["日付を指定"],
                index=1,
                key="period_range_angle_tab",
            )
            date_range = None
            if period == "日付を指定":
                date_range = st.date_input(
                    "分析期間", value=(min_date, max_date), key="range_angle_tab"
                )
            sel_conds = st.multiselect(
                "打撃条件 (U列)",
                all_possible_conds,
                default=all_possible_conds,
                key="cond_angle_tab",
            )
    pdf_b = add_blasts_to_df(pdf)
    valid_metrics = _get_valid_metrics(pdf_b)
    with c2:
        target_metric = st.selectbox("分析指標", valid_metrics, key="m_angle_tab")
    mask = pdf[cond_col].isin(sel_conds)
    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
        mask &= (pdf["Date_Only"] >= date_range[0]) & (
            pdf["Date_Only"] <= date_range[1]
        )
    vdf = latest_days(pdf[mask], player_col, PERIOD_DAYS.get(period)).copy()
    if vdf.empty:
        st.warning("⚠️ 一致するデータがありません。")
        return
    vdf = add_blasts_to_df(vdf)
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
    if not angle_col_name or not speed_col_name or target_metric not in vdf.columns:
        st.info("打球角度または打球速度のデータがありません。")
        return
    st.subheader(
        f"📐 打球角度 (3°刻み) × 打球速度 (10km/h刻み) 別 {target_metric} マップ"
    )
    ang_cleaned = pd.to_numeric(
        vdf[angle_col_name].astype(str).str.replace("°", "").str.strip(),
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
    metric_cleaned = _extract_metric_series(vdf, target_metric)
    angle_df = pd.DataFrame(
        {"angle": ang_cleaned, "speed": spd_cleaned, "metric_val": metric_cleaned}
    ).dropna()
    angle_df = angle_df[(angle_df["angle"] >= -51) & (angle_df["angle"] <= 51)]
    if angle_df.empty:
        st.info("マップを描画できる打球データがありません。")
        return
    bins_angle = np.arange(-51, 54, 3)
    min_spd = int(np.floor(angle_df["speed"].min() / 10) * 10)
    max_spd = int(np.ceil(angle_df["speed"].max() / 10) * 10)
    if min_spd >= max_spd:
        max_spd = min_spd + 10
    bins_speed = np.arange(max(30, min_spd), min(180, max_spd + 10), 10)
    angle_df["bin_ang"] = pd.cut(angle_df["angle"], bins=bins_angle, right=False)
    angle_df["bin_spd"] = pd.cut(angle_df["speed"], bins=bins_speed, right=False)
    grouped = (
        angle_df.groupby(["bin_ang", "bin_spd"], observed=False)
        .agg(count=("metric_val", "count"), mean_val=("metric_val", "mean"))
        .reset_index()
    )
    grouped_valid = grouped[grouped["count"] > 0].copy()
    if grouped_valid.empty:
        st.info("マップを描画できる打球データがありません。")
        return
    r_list, base_list, theta_list, width_list, color_list, hover_text_list = (
        [],
        [],
        [],
        [],
        [],
        [],
    )
    text_r, text_theta, text_val = [], [], []
    fmt = ".3f" if any(k in target_metric for k in OV_DIGITS3) else ".1f"
    for _, row in grouped_valid.iterrows():
        ang_b, spd_b = row["bin_ang"], row["bin_spd"]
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
            f"n={row['count']}<br>"
            f"Average {target_metric}: {m_val:{fmt}}"
        )
        text_r.append((spd_start + spd_end) / 2.0)
        text_theta.append(ang_center)
        val_str = f"{m_val:{fmt}}"
        if "xwOBA" in target_metric or "xBA" in target_metric:
            val_str = val_str.replace("0.", ".")
        text_val.append(val_str)
    is_time = "時間" in target_metric
    colorscale = "YlOrRd_r" if is_time else "YlOrRd"
    if "xBA" in target_metric:
        cmin_val, cmax_val = 0.0, 0.6
    elif "xwOBA" in target_metric:
        cmin_val, cmax_val = 0.0, 0.8
    else:
        cmin_val = float(grouped_valid["mean_val"].min())
        cmax_val = float(grouped_valid["mean_val"].max())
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
                    text=f"Average {target_metric}",
                    font=dict(size=14, color="black"),
                ),
                thickness=20,
                len=0.8,
                tickfont=dict(size=13, color="black"),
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
            textfont=dict(size=14, color="black", weight="bold"),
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
                tickfont=dict(size=14, color="black"),
                title=dict(text="打球速度 (km/h)", font=dict(size=15, color="black")),
                angle=90,
            ),
            angularaxis=dict(
                direction="counterclockwise",
                period=360,
                tickmode="array",
                tickvals=list(range(-50, 51, 10)),
                ticktext=[f"{a}°" for a in range(-50, 51, 10)],
                tickfont=dict(size=15, color="black"),
            ),
        ),
        margin=dict(l=50, r=50, t=50, b=50),
        height=950,
        showlegend=False,
    )
    st.plotly_chart(fig_angle, use_container_width=True)


# =========================================================
# 🎨 9分割ゾーン（カード型デザイン：比較分析・試合分析）
# =========================================================
ZONE_CSS = """
<style>
[data-testid="stMainBlockContainer"]{padding-top:2.6rem !important}
.zn-h{font-size:1.45rem;font-weight:900;margin:0 0 2px;padding-left:52px}
.zn-row{display:grid;grid-template-columns:1fr;gap:18px;margin:8px 0 16px}
.zn-row.one{grid-template-columns:1fr;justify-content:stretch}
.zn-frame{border-radius:16px;padding:16px 18px;color:#fff;
  background:linear-gradient(160deg,#111c3a,#070b18);border:1px solid rgba(96,165,250,.45);
  box-shadow:0 6px 18px rgba(2,6,23,.3)}
.zn-head{display:flex;align-items:center;justify-content:space-between;gap:8px;
  padding-bottom:8px;margin-bottom:12px;border-bottom:2px solid;border-image:linear-gradient(90deg,#ef4444,#3b82f6,transparent) 1}
.zn-name{font-size:1.25rem;font-weight:900}
.zn-diff{font-size:.9rem;font-weight:800;border-radius:999px;padding:3px 12px;white-space:nowrap;
  background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2)}
.zn-pair{display:flex;gap:16px;flex-wrap:wrap}
.zn-panel{flex:1;min-width:280px;border-radius:12px;padding:12px 14px;
  background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.12)}
.zn-panel.lead{border-color:#fbbf24;box-shadow:0 0 12px rgba(251,191,36,.35)}
.zn-title{display:flex;justify-content:space-between;align-items:center;gap:6px;font-weight:800;font-size:1rem;
  white-space:nowrap;overflow:hidden}
.zn-lead{font-size:.72rem;font-weight:900;color:#111827;border-radius:999px;padding:1px 8px;
  background:linear-gradient(135deg,#fde68a,#f59e0b)}
.zn-avg{display:flex;align-items:baseline;gap:8px;margin-bottom:8px}
.zn-avg small{font-size:.65rem;opacity:.7;letter-spacing:.08em;text-transform:uppercase}
.zn-avg b{font-size:2rem;font-weight:900;line-height:1.15}
.zn-avg span{font-size:.78rem;opacity:.75;margin-left:auto}
.zn-axis-x,.zn-board{display:grid;grid-template-columns:20px repeat(3,minmax(0,1fr));gap:6px}
.zn-axis-x{font-size:.75rem;opacity:.78;text-align:center;margin-bottom:4px}
.zn-axis-y{display:flex;align-items:center;justify-content:center;font-size:.78rem;opacity:.78}
.zn-cell{position:relative;height:82px;border-radius:10px;display:flex;flex-direction:column;
  align-items:center;justify-content:center;border:1px solid rgba(255,255,255,.25);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.3),inset 0 -6px 10px rgba(0,0,0,.12)}
.zn-cell b{font-size:1.35rem;font-weight:900;line-height:1.1}
.zn-cell i{font-style:normal;font-size:.72rem;font-weight:700;opacity:.88;line-height:1.2}
.zn-cell.empty{background:rgba(255,255,255,.05);box-shadow:none;border:1px dashed rgba(255,255,255,.18);color:#64748b}
.zn-cell.hot{outline:3px solid #fbbf24;outline-offset:0}
.zn-none{padding:40px 0;text-align:center;opacity:.6;font-size:.95rem}
.zn-legend{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;font-size:.82rem;opacity:.88;margin:8px 0}
.zn-legend span::before{content:"";display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:4px;vertical-align:-2px;background:var(--c)}
.zn-vs{display:flex;align-items:center;justify-content:center;gap:22px;border-radius:12px;padding:8px 14px;
  margin:4px 0;color:#fff;background:linear-gradient(105deg,#7f1d1d,#0f172a 40%,#0f172a 60%,#1e3a8a)}
.zn-face{display:flex;align-items:center;gap:9px;font-weight:800;min-width:0}
.zn-face.r{flex-direction:row-reverse;text-align:right}
.zn-face img,.zn-face .ph{width:44px;height:52px;border-radius:8px;object-fit:cover;object-position:top;
  display:flex;align-items:center;justify-content:center;background:rgba(255,255,255,.08);border:2px solid #ef4444}
.zn-face.r img,.zn-face.r .ph{border-color:#3b82f6}
.zn-face small{display:block;font-size:.6rem;letter-spacing:.14em;opacity:.75}
.zn-vsmark{font-size:1.8rem;font-weight:900;font-style:italic;color:#fbbf24;text-align:center}
.cmp-player-box{text-align:center;padding:8px;border-radius:12px;background:rgba(15,23,42,.7);border:1px solid rgba(255,255,255,.16)}
.cmp-player-name{font-size:.92rem;font-weight:900;color:#fff;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cmp-player-photo{width:100%;max-width:140px;height:170px;object-fit:cover;object-position:top;border-radius:10px;border:2px solid #ef4444;display:inline-block}
.cmp-player-photo.b{border-color:#3b82f6}
.cmp-player-empty{width:100%;max-width:140px;height:170px;margin:0 auto;border-radius:10px;background:rgba(255,255,255,.08);display:flex;align-items:center;justify-content:center;color:#cbd5e1;font-size:2rem}
.gm-block{border-radius:14px;padding:14px 16px;margin-bottom:6px;color:#fff;
  background:linear-gradient(135deg,#1e293b,#0f172a);border:1px solid rgba(96,165,250,.35)}
.gm-block-title{font-size:.95rem;font-weight:800;opacity:.92;margin-bottom:6px}
.gm-block-avg{font-size:2rem;font-weight:900;color:#fbbf24;line-height:1.1;margin-bottom:8px}
.gm-block-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;font-size:.78rem;
  border-top:1px solid rgba(255,255,255,.14);padding-top:8px}
.gm-stat{background:rgba(255,255,255,.07);border-radius:8px;padding:5px 6px;text-align:center}
.gm-stat small{display:block;font-size:.62rem;opacity:.75}
.gm-stat b{font-size:.95rem}
.zn-minis{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px}
.zn-mini{border-radius:10px;padding:8px;text-align:center;line-height:1.3;border:1px solid rgba(255,255,255,.14)}
.zn-mini .t{font-size:.74rem;font-weight:800;opacity:.9}
.zn-mini .v{font-size:1.45rem;font-weight:900;line-height:1.15}
.zn-mini .s{font-size:.7rem;opacity:.88;white-space:nowrap}
.st-key-zn_select{border:2px solid #3b82f6 !important;border-radius:12px;padding:6px 12px;
  background:linear-gradient(135deg,rgba(59,130,246,.14),rgba(239,68,68,.08))}
.st-key-zn_select label p{font-weight:800;font-size:.8rem}
.st-key-zn_select div[data-baseweb="select"]>div{border:2px solid #60a5fa;border-radius:10px;font-weight:700}
.st-key-zn_select div[role="radiogroup"]{gap:4px}
.st-key-zn_select div[role="radiogroup"] label{border:1px solid rgba(96,165,250,.7);border-radius:999px;padding:1px 9px;margin:0}
.st-key-zn_select div[role="radiogroup"] label:has(input:checked){border-color:#f59e0b;
  background:linear-gradient(135deg,rgba(239,68,68,.22),rgba(59,130,246,.3))}
</style>
"""
COMPARE_SCALES = [
    ("時間", 0.015),
    ("アッパースイング度", 5.0),
    ("打球角度", 8.0),
    ("手の最大スピード", 0.25),
    ("ミート力", 15.0),
    (BLASTS_COL, 15.0),
    ("xwOBA", 0.1),
    ("xBA", 0.1),
    ("バットスピード", 6.0),
    ("打球速度", 10.0),
    ("パワー", 0.6),
    ("飛距離", 15.0),
]


def _resolve_metric_in_df(df, metric_label):
    if df is None or df.empty:
        return None
    if metric_label == BLASTS_COL:
        return BLASTS_COL
    if metric_label in df.columns:
        return metric_label
    key = re.sub(r"\s*\(.*?\)", "", str(metric_label)).strip()
    return _resolve_col(df.columns, key)


def _metric_fmt(metric_name):
    if "手の最大スピード" in metric_name:
        return ".2f"
    if any(k in metric_name for k in ["時間", "xwOBA", "xBA"]):
        return ".3f"
    return ".1f"


def _goodness(metric_name, value, row=1):
    if "時間" in metric_name:
        return -value
    if "アッパースイング度" in metric_name:
        return -abs(value - [6.5, 11.5, 15.0][row])
    if "打球角度" in metric_name:
        return -abs(value - 15.0)
    if "手の最大スピード" in metric_name:
        return -abs(value - 3.1)
    if any(k in metric_name for k in ["角度", "方向", "投球"]):
        return None
    return value


def _compare_color(metric_name, value, ref, row):
    mine, other = _goodness(metric_name, value, row), _goodness(metric_name, ref, row)
    if mine is None:
        return "#cbd5e1", "#111827"
    scale = next(
        (s for k, s in COMPARE_SCALES if k in metric_name), max(abs(ref) * 0.08, 1e-9)
    )
    diff = mine - other
    fmt = _metric_fmt(metric_name)
    if f"{value:{fmt}}" == f"{ref:{fmt}}" or diff == 0:
        return "#f1f5f9", "#111827"
    strength = 0.18 + 0.82 * min(abs(diff) / scale, 1.0)
    base = (220, 38, 38) if diff > 0 else (29, 78, 216)
    rgb = [int(255 + (b - 255) * strength) for b in base]
    return f"rgb({rgb[0]},{rgb[1]},{rgb[2]})", "#fff" if strength > 0.55 else "#111827"


def _zone_stats(df, vals):
    total, count = np.zeros((3, 3)), np.zeros((3, 3), dtype=int)
    if "StrikeZoneX" not in df.columns or "StrikeZoneY" not in df.columns:
        return total, count
    work = pd.DataFrame(
        {
            "x": pd.to_numeric(df["StrikeZoneX"], errors="coerce"),
            "y": pd.to_numeric(df["StrikeZoneY"], errors="coerce"),
            "v": vals,
        }
    ).replace([np.inf, -np.inf], np.nan)
    for x, y, v in work.dropna().itertuples(index=False):
        c = 0 if x < SZ_X_TH1 else 1 if x <= SZ_X_TH2 else 2
        r = 0 if y > SZ_Y_TH2 else 1 if y > SZ_Y_TH1 else 2
        total[r, c] += v
        count[r, c] += 1
    return np.divide(total, count, out=np.zeros((3, 3)), where=count > 0), count


def _zone_board_html(metric_name, grid, count, ref=None, neutral=False, hand="右"):
    fmt = _metric_fmt(metric_name)
    is_rate = "xwOBA" in metric_name or "xBA" in metric_name
    is_pct = "ミート力" in metric_name
    best = None
    if ref is None and not neutral and (count > 0).sum() >= 2:
        scored = np.full((3, 3), -np.inf)
        for r in range(3):
            for c in range(3):
                g = _goodness(metric_name, grid[r, c], r)
                if count[r, c] and g is not None:
                    scored[r, c] = g
        if np.isfinite(scored).any():
            best = np.unravel_index(np.argmax(scored), scored.shape)
    if hand == "左":
        x_labels = ["外", "中", "内"]
        col_order = [2, 1, 0]
    else:
        x_labels = ["内", "中", "外"]
        col_order = [0, 1, 2]
    html = (
        f"<div class='zn-axis-x'><div></div>"
        f"<div>{x_labels[0]}</div><div>{x_labels[1]}</div><div>{x_labels[2]}</div></div>"
        f"<div class='zn-board'>"
    )
    for r, height in enumerate(["高", "中", "低"]):
        html += f"<div class='zn-axis-y'>{height}</div>"
        for c in col_order:
            if count[r, c] == 0:
                html += "<div class='zn-cell empty'><b>–</b></div>"
                continue
            v = grid[r, c]
            extra = ""
            if neutral:
                bg, fg = "#e2e8f0", "#111827"
            elif ref is not None:
                if ref[1][r, c]:
                    bg, fg = _compare_color(metric_name, v, ref[0][r, c], r)
                    extra = f"<i>{v - ref[0][r, c]:+{fmt}}{'%' if is_pct else ''}</i>"
                else:
                    bg, fg = "#94a3b8", "#111827"
                    extra = "<i>比較なし</i>"
            else:
                bg, fg = get_color(v, metric_name, row_idx=r, eff_val=v)
            txt = f"{v:{fmt}}{'%' if is_pct else ''}"
            if is_rate:
                txt = txt.replace("0.", ".", 1)
            hot = " hot" if best == (r, c) else ""
            html += (
                f"<div class='zn-cell{hot}' style='background:{bg};color:{fg}'>"
                f"<b>{txt}</b>{extra}<i>n={count[r, c]}</i></div>"
            )
    return html + "</div>"


def _build_side(title, df, metric_label, hand="右"):
    m_col = _resolve_metric_in_df(df, metric_label)
    vals = pd.Series(dtype=float)
    if m_col is not None and not df.empty:
        vals = _extract_metric_series(df, m_col)
        vals = vals.replace([np.inf, -np.inf], np.nan).dropna()
    if vals.empty:
        return dict(
            title=title, avg=None, n=0, grid=None, count=None, sub="", hand=hand
        )
    grid, count = _zone_stats(df.loc[vals.index], vals)
    return dict(
        title=title, avg=vals.mean(), n=len(vals), grid=grid, count=count, sub="", hand=hand
    )


def _build_group_side(title, df, player_col, players, metric_label, hand="右"):
    sides = [
        _build_side(p, df[df[player_col] == p], metric_label, hand=hand) for p in players
    ]
    sides = [s for s in sides if s["avg"] is not None]
    if not sides:
        return dict(
            title=title, avg=None, n=0, grid=None, count=None, sub="", hand=hand
        )
    grids = np.stack([s["grid"] for s in sides])
    counts = np.stack([s["count"] for s in sides])
    members = (counts > 0).sum(axis=0)
    grid = np.divide(
        (grids * (counts > 0)).sum(axis=0),
        members,
        out=np.zeros((3, 3)),
        where=members > 0,
    )
    return dict(
        title=title,
        avg=float(np.mean([s["avg"] for s in sides])),
        n=sum(s["n"] for s in sides),
        grid=grid,
        count=counts.sum(axis=0),
        sub=f"{len(sides)}名",
        hand=hand,
    )


def _top_players(df, player_col, metric_label, size=5):
    m_col = _resolve_metric_in_df(df, metric_label)
    if m_col is None:
        return []
    work = df[[player_col]].copy()
    work["v"] = _extract_metric_series(df, m_col).replace([np.inf, -np.inf], np.nan)
    if "アッパースイング度" in metric_label:
        work["v"] = upper_hit_series(
            pd.DataFrame(
                {
                    "_upper": work["v"],
                    "_zoneY": pd.to_numeric(df["StrikeZoneY"], errors="coerce"),
                }
            )
        )
    g = work.dropna().groupby(player_col)["v"].agg(["mean", "count"])
    enough = g[g["count"] >= HOME_MIN_SWINGS_DEFAULT]
    g = enough if not enough.empty else g
    if "アッパースイング度" in metric_label:
        score = g["mean"]
    else:
        score = g["mean"].map(lambda v: _goodness(metric_label, v))
    return score.dropna().sort_values(ascending=False).head(size).index.tolist()


def _zone_panel_html(side, metric_label, ref=None, neutral=False, lead=False):
    title = _esc(side["title"])
    hand = side.get("hand", "右")
    if side["avg"] is None:
        return (
            f"<div class='zn-panel'><div class='zn-title'>{title}（{hand}打）</div>"
            f"<div class='zn-none'>該当データがありません</div></div>"
        )
    lead_badge = "<span class='zn-lead'>LEAD</span>" if lead else ""
    sub = f"{side['sub']}・" if side["sub"] else ""
    unit_suffix = "%" if "ミート力" in metric_label else ""
    return (
        f"<div class='zn-panel{' lead' if lead else ''}'>"
        f"<div class='zn-title'><span>{title}（{hand}打）</span>{lead_badge}</div>"
        f"<div class='zn-avg'><small>Average</small><b>{side['avg']:{_metric_fmt(metric_label)}}{unit_suffix}</b>"
        f"<span>{sub}n={side['n']}</span></div>"
        f"{_zone_board_html(metric_label, side['grid'], side['count'], ref, neutral, hand=hand)}</div>"
    )


def _compare_frame_html(left, right, metric_label, right_is_base=False):
    both = left["avg"] is not None and right["avg"] is not None
    leads, diff_html = [False, False], ""
    unit_suffix = "%" if "ミート力" in metric_label else ""
    if both:
        diff = left["avg"] - right["avg"]
        diff_html = (
            f"<span class='zn-diff'>差 {diff:+{_metric_fmt(metric_label)}}{unit_suffix}</span>"
        )
        a, b = _goodness(metric_label, left["avg"]), _goodness(metric_label, right["avg"])
        fmt = _metric_fmt(metric_label)
        tie = f"{left['avg']:{fmt}}" == f"{right['avg']:{fmt}}"
        if a is not None and not tie and "アッパースイング度" not in metric_label:
            leads = [a > b, b > a and not right_is_base]
    ref_l = (right["grid"], right["count"]) if right["avg"] is not None else None
    ref_r = (left["grid"], left["count"]) if left["avg"] is not None else None
    return (
        f"<div class='zn-frame'><div class='zn-head'>"
        f"<span class='zn-name'>📊 {_esc(metric_label)}</span>{diff_html}</div>"
        f"<div class='zn-pair'>"
        f"{_zone_panel_html(left, metric_label, ref=ref_l, lead=leads[0])}"
        f"{_zone_panel_html(right, metric_label, ref=None if right_is_base else ref_r, neutral=right_is_base, lead=leads[1])}"
        f"</div></div>"
    )


def _player_face_html(player, caption, side="", icon="⚾"):
    url = _get_player_photo_url(player)
    uri = _fetch_photo_data_uri(url) if url else ""
    img = (
        f"<img src='{uri}' alt='{_esc(player)}'/>"
        if uri
        else f"<div class='ph'>{icon}</div>"
    )
    return (
        f"<div class='zn-face {side}'>{img}<div><small>{_esc(caption)}</small>{_esc(player)}</div></div>"
    )


LEGEND_HTML = (
    "<div class='zn-legend'><span style='--c:#dc2626'>比較相手より良い</span>"
    "<span style='--c:#1d4ed8'>比較相手より劣る</span><span style='--c:#f1f5f9'>互角</span>"
    "<span style='--c:#cbd5e1'>優劣なし・基準側</span>（色が濃いほど差が大きい）</div>"
)


def render_compare_tab(db_df, db_game, model, login_player=None):
    st.markdown(OV_CSS + ZONE_CSS, unsafe_allow_html=True)
    st.markdown("<div class='zn-h'>⚔️ 比較分析</div>", unsafe_allow_html=True)
    if db_df is None or db_df.empty:
        st.info("該当年の練習データがまだ登録されていません。")
        return
    player_col = (
        "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
    )
    practice_players = _order_players_with_login(
        db_df[player_col].dropna().unique().tolist(), login_player
    )
    if not practice_players:
        st.info("対象選手データがありません。")
        return
    mode_same, mode_other = "練習 vs 試合", "他の選手・チーム"
    select_box = st.container(key="zn_select")
    if st.session_state.get("compare_mode", mode_same) == mode_same:
        with select_box:
            c0, c1, c2 = st.columns([2, 3, 2])
        mode = c0.radio("比較モード", [mode_same, mode_other], key="compare_mode")
        if st.session_state.get("same_player_sel") not in practice_players:
            st.session_state["same_player_sel"] = practice_players[0]
        target_player = c1.selectbox(
            "👤 選手を選択", practice_players, key="same_player_sel"
        )
        period = c2.selectbox("📅 期間", PERIODS, index=1, key="cmp_period")
        p_prac = db_df[db_df[player_col] == target_player].copy()
        p_prac = latest_days(
            calculate_xwoba_xba_df(p_prac, model), player_col, PERIOD_DAYS[period]
        )
        p_prac = add_blasts_to_df(p_prac)
        p_game = pd.DataFrame()
        if db_game is not None and not db_game.empty:
            g_pcol = (
                "Player Name" if "Player Name" in db_game.columns else db_game.columns[-1]
            )
            p_game = db_game[db_game[g_pcol] == target_player].copy()
            if not p_game.empty:
                if "StrikeZoneX" not in p_game.columns and "コース" in p_game.columns:
                    coords = p_game["コース"].apply(convert_course_to_coord)
                    p_game["StrikeZoneX"] = [c[0] for c in coords]
                    p_game["StrikeZoneY"] = [c[1] for c in coords]
                p_game = latest_days(
                    calculate_xwoba_xba_df(p_game, model), g_pcol, PERIOD_DAYS[period]
                )
                p_game = add_blasts_to_df(p_game)
        p_hand = PLAYER_HANDS.get(target_player, "右")
        st.markdown(
            f"<div class='zn-vs'>{_player_face_html(target_player, f'PRACTICE 練習（{p_hand}打）')}"
            f"<div class='zn-vsmark'>VS</div>"
            f"{_player_face_html(target_player, f'GAME 試合（{p_hand}打）', 'r')}</div>"
            + LEGEND_HTML,
            unsafe_allow_html=True,
        )

        def frame(label):
            return _compare_frame_html(
                _build_side("練習", p_prac, label, hand=p_hand),
                _build_side("試合", p_game, label, hand=p_hand),
                label,
            )

        fixed_labels = [
            "バットスピード (km/h)",
            "スイング時間 (秒)",
            "アッパースイング度 (°)",
        ]
        for l in fixed_labels:
            st.markdown(f"<div class='zn-row one'>{frame(l)}</div>", unsafe_allow_html=True)
        extra = [m for m in _get_valid_metrics(p_prac) if m not in fixed_labels]
        if extra:
            custom = st.selectbox(
                "➕ 追加で比較する指標を選択（1つ）", extra, key="same_custom_metric"
            )
            st.markdown(
                f"<div class='zn-row one'>{frame(custom)}</div>", unsafe_allow_html=True
            )
        return
    with select_box:
        c0, c1, c2, c3, c4, c5 = st.columns([1.9, 1.7, 1.6, 1.7, 1.9, 1.4])
    c0.radio("比較モード", [mode_same, mode_other], key="compare_mode")
    if st.session_state.get("cmp_pa") not in practice_players:
        st.session_state["cmp_pa"] = practice_players[0]
    player_a = c1.selectbox("🔴 選手A", practice_players, key="cmp_pa")
    opp_type = c2.selectbox(
        "🆚 比較対象", ["他の選手", "Team Average", "Team Top5"], key="cmp_opp"
    )
    player_b = None
    if opp_type == "他の選手":
        others = [p for p in practice_players if p != player_a]
        if not others:
            st.info("比較するには2名以上の選手データが必要です。")
            return
        if st.session_state.get("cmp_pb") not in others:
            st.session_state["cmp_pb"] = others[0]
        player_b = c3.selectbox("🔵 選手B", others, key="cmp_pb")
    period = c5.selectbox("📅 期間", PERIODS, index=1, key="cmp_period")
    df_all = latest_days(
        calculate_xwoba_xba_df(db_df.copy(), model), player_col, PERIOD_DAYS[period]
    )
    df_all = add_blasts_to_df(df_all)
    target_metric = c4.selectbox(
        "📊 比較する指標", _get_valid_metrics(df_all), key="cmp_other_metric"
    )
    labels_a, scores_a = _calc_hex_scores_for_player(df_all, player_col, player_a)
    hand_a = PLAYER_HANDS.get(player_a, "右")
    if opp_type == "他の選手":
        labels_b, scores_b = _calc_hex_scores_for_player(df_all, player_col, player_b)
        b_name, b_icon = player_b, "⚾"
        hand_b = PLAYER_HANDS.get(player_b, "右")
        b_uri = _fetch_photo_data_uri(_get_player_photo_url(player_b))
    elif opp_type == "Team Average":
        scores_b, labels_b = [], []
        for key, label, mode in OV_HEX_SPECS:
            col = _resolve_col(df_all.columns, key)
            if col is None:
                val = np.nan
            elif mode == "upper":
                zy = (
                    pd.to_numeric(df_all["StrikeZoneY"], errors="coerce")
                    if "StrikeZoneY" in df_all.columns
                    else np.nan
                )
                val = (
                    upper_hit_series(
                        pd.DataFrame({"_upper": _to_num(df_all[col]), "_zoneY": zy})
                    )
                    .groupby(df_all[player_col])
                    .mean()
                    .mean()
                )
            else:
                val = _to_num(df_all[col]).groupby(df_all[player_col]).mean().mean()
            labels_b.append(label)
            scores_b.append(_score_value_by_color_rule(val, mode))
        b_name, b_icon, hand_b, b_uri = "Team Average", "👥", hand_a, ""
    else:
        top = _top_players(df_all, player_col, target_metric)
        top_df = df_all[df_all[player_col].isin(top)] if top else df_all
        scores_b, labels_b = [], []
        for key, label, mode in OV_HEX_SPECS:
            col = _resolve_col(top_df.columns, key)
            if col is None:
                val = np.nan
            elif mode == "upper":
                zy = (
                    pd.to_numeric(top_df["StrikeZoneY"], errors="coerce")
                    if "StrikeZoneY" in top_df.columns
                    else np.nan
                )
                val = (
                    upper_hit_series(
                        pd.DataFrame({"_upper": _to_num(top_df[col]), "_zoneY": zy})
                    )
                    .groupby(top_df[player_col])
                    .mean()
                    .mean()
                )
            else:
                val = _to_num(top_df[col]).groupby(top_df[player_col]).mean().mean()
            labels_b.append(label)
            scores_b.append(_score_value_by_color_rule(val, mode))
        b_name, b_icon, hand_b, b_uri = f"Team Top{len(top) or 5}", "🏆", hand_a, ""
    a_uri = _fetch_photo_data_uri(_get_player_photo_url(player_a))
    col_a_p, col_a_h, col_vs, col_b_h, col_b_p = st.columns(
        [1.0, 1.8, 0.45, 1.8, 1.0], vertical_alignment="center"
    )
    with col_a_p:
        media_a = (
            f"<img src='{a_uri}' class='cmp-player-photo'/>"
            if a_uri
            else "<div class='cmp-player-empty'>⚾</div>"
        )
        st.markdown(
            f"<div class='cmp-player-box'><div class='cmp-player-name'>{_esc(player_a)}（{hand_a}打）</div>{media_a}</div>",
            unsafe_allow_html=True,
        )
    with col_a_h:
        st.plotly_chart(
            _build_mini_hex_fig(
                labels_a,
                scores_a,
                line_color="#ef4444",
                fill_color="rgba(239,68,68,0.28)",
                height=230,
            ),
            use_container_width=True,
            config={"displayModeBar": False},
            key="cmp_hex_a",
        )
    with col_vs:
        st.markdown("<div class='zn-vsmark'>VS</div>", unsafe_allow_html=True)
    with col_b_h:
        st.plotly_chart(
            _build_mini_hex_fig(
                labels_b,
                scores_b,
                line_color="#3b82f6",
                fill_color="rgba(59,130,246,0.28)",
                height=230,
            ),
            use_container_width=True,
            config={"displayModeBar": False},
            key="cmp_hex_b",
        )
    with col_b_p:
        media_b = (
            f"<img src='{b_uri}' class='cmp-player-photo b'/>"
            if b_uri
            else f"<div class='cmp-player-empty'>{b_icon}</div>"
        )
        b_label = f"{b_name}（{hand_b}打）" if opp_type == "他の選手" else b_name
        st.markdown(
            f"<div class='cmp-player-box'><div class='cmp-player-name'>{_esc(b_label)}</div>{media_b}</div>",
            unsafe_allow_html=True,
        )
    left = _build_side(
        player_a, df_all[df_all[player_col] == player_a], target_metric, hand=hand_a
    )
    note = ""
    if opp_type == "他の選手":
        right = _build_side(
            player_b,
            df_all[df_all[player_col] == player_b],
            target_metric,
            hand=hand_b,
        )
    elif opp_type == "Team Average":
        right = _build_group_side(
            "Team Average",
            df_all,
            player_col,
            practice_players,
            target_metric,
            hand=hand_a,
        )
    else:
        top = _top_players(df_all, player_col, target_metric)
        right = _build_group_side(
            "Team Top5", df_all, player_col, top, target_metric, hand=hand_a
        )
        note = (
            "Top5: " + " ／ ".join(top)
            if top
            else "この指標は優劣を決められないため、Top5は表示できません。"
        )
    st.markdown(
        LEGEND_HTML
        + f"<div class='zn-row one'>{_compare_frame_html(left, right, target_metric, opp_type != '他の選手')}</div>",
        unsafe_allow_html=True,
    )
    if note:
        st.caption(note)


# =========================================================
# 🏟️ 試合分析
# =========================================================
GAME_MAIN_METRICS = ["バットスピード", "スイング時間", "アッパースイング度"]


def _game_card_html(metric, player_df, team_df, player_col, view_mode, hand="右"):
    fmt = _metric_fmt(metric)
    unit_suffix = "%" if "ミート力" in metric else ""

    def part(df, mode):
        if mode == "0,1ストライク":
            return df[df["_strike"] != 2]
        if mode == "2ストライク":
            return df[df["_strike"] == 2]
        return df

    minis = ""
    for title, mode, bg in [
        ("全体", "全状況", "linear-gradient(145deg,#334155,#0f172a)"),
        ("0,1ストライク", "0,1ストライク", "linear-gradient(145deg,#1d4ed8,#0f172a)"),
        ("2ストライク", "2ストライク", "linear-gradient(145deg,#b91c1c,#0f172a)"),
    ]:
        mine = _build_side("", part(player_df, mode), metric, hand=hand)
        team_part = part(team_df, mode)
        team = _build_group_side(
            "",
            team_part,
            player_col,
            team_part[player_col].dropna().unique(),
            metric,
            hand=hand,
        )
        avg_txt = f"{mine['avg']:{fmt}}{unit_suffix}" if mine["avg"] is not None else "-"
        team_txt = (
            f"{team['avg']:{fmt}}{unit_suffix}" if team["avg"] is not None else "-"
        )
        minis += (
            f"<div class='zn-mini' style='background:{bg}'><div class='t'>{title}</div>"
            f"<div class='v'>{avg_txt}</div><div class='s'>Team {team_txt}</div>"
            f"<div class='s'>n={mine['n']}</div></div>"
        )
    shown = _build_side("", part(player_df, view_mode), metric, hand=hand)
    board = (
        _zone_board_html(metric, shown["grid"], shown["count"], hand=hand)
        if shown["avg"] is not None
        else "<div class='zn-none'>該当データがありません</div>"
    )
    return (
        f"<div class='zn-frame'><div class='zn-head'><span class='zn-name'>📊 {_esc(metric)}（{hand}打・捕手目線）</span>"
        f"<span class='zn-diff'>{_esc(view_mode)}</span></div>"
        f"<div class='zn-minis'>{minis}</div>{board}</div>"
    )


def render_game_tab(db_game, model, target_player):
    st.markdown(OV_CSS + ZONE_CSS, unsafe_allow_html=True)
    st.markdown("<div class='zn-h'>🏟️ 試合分析</div>", unsafe_allow_html=True)
    if db_game is None or db_game.empty:
        st.info("該当年の試合データ (game_data.csv) が登録されていません。")
        return
    player_col = (
        "Player Name" if "Player Name" in db_game.columns else db_game.columns[-1]
    )
    opponent_col, strike_col = db_game.columns[0], db_game.columns[2]
    all_g = db_game.copy()
    if "StrikeZoneX" not in all_g.columns and "コース" in all_g.columns:
        coords = all_g["コース"].apply(convert_course_to_coord)
        all_g["StrikeZoneX"] = [c[0] for c in coords]
        all_g["StrikeZoneY"] = [c[1] for c in coords]
    all_g["_strike"] = pd.to_numeric(all_g[strike_col], errors="coerce")
    all_g["_day"] = pd.to_datetime(
        all_g["DateTime"].astype(str).str.slice(0, 10),
        format="%Y-%m-%d",
        errors="coerce",
    )
    all_g["_match"] = (
        all_g[opponent_col].astype(str)
        + " ("
        + all_g["DateTime"].astype(str).str[:10]
        + ")"
    )
    all_g = calculate_xwoba_xba_df(all_g.dropna(subset=["_day"]), model)
    all_g = add_blasts_to_df(all_g)
    mine = all_g[all_g[player_col] == target_player]
    if mine.empty:
        st.warning(f"{target_player} の試合データがありません。")
        return
    hand = PLAYER_HANDS.get(target_player, "右")
    st.markdown(
        f"<div class='zn-vs' style='justify-content:space-between'>"
        f"{_player_face_html(target_player, 'GAME 試合')}"
        f"<div style='font-size:.75rem;opacity:.85;text-align:right'>{hand}打者の視点（捕手目線）<br>"
        f"選手の切り替えは左上の「☰」から</div></div>",
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    period = c1.selectbox(
        "📅 期間",
        [
            "最新30日分",
            "最新の1日",
            "最新7日分",
            "直近3ヶ月",
            "直近6ヶ月",
            "直近1年間",
            "全期間",
            "日付を直接指定",
        ],
        key="period_preset_tab4",
    )
    latest = mine["_day"].max()
    day_counts = {"最新30日分": 30, "最新7日分": 7}
    month_spans = {"直近3ヶ月": 90, "直近6ヶ月": 180, "直近1年間": 365}
    if period in day_counts:
        pool = latest_days(all_g, player_col, day_counts[period], day_col="_day")
    elif period == "最新の1日":
        pool = all_g[all_g["_day"] == latest]
    elif period in month_spans:
        pool = all_g[
            (all_g["_day"] >= latest - pd.Timedelta(days=month_spans[period]))
            & (all_g["_day"] <= latest)
        ]
    elif period == "日付を直接指定":
        lo, hi = mine["_day"].min().date(), latest.date()
        picked = st.date_input(
            "📅 期間を直接指定",
            value=(lo, hi),
            min_value=lo,
            max_value=hi,
            key="date_range_tab4",
        )
        if isinstance(picked, (list, tuple)) and len(picked) == 2:
            lo, hi = picked
        pool = all_g[(all_g["_day"].dt.date >= lo) & (all_g["_day"].dt.date <= hi)]
    else:
        pool = all_g
    mine = pool[pool[player_col] == target_player].copy()
    if mine.empty:
        st.warning("選択された期間に一致するデータがありません。")
        return
    cats = ["全試合"] + sorted(mine["試合区別"].dropna().unique().tolist())
    category = c2.selectbox("試合種別を選択", cats, key="cat_tab4")
    if category != "全試合":
        pool = pool[pool["試合区別"] == category].copy()
        mine = mine[mine["試合区別"] == category].copy()
    matches = ["全試合合計"] + sorted(mine["_match"].unique().tolist(), reverse=True)
    match = c3.selectbox("試合（対戦相手）を選択", matches, key="match_tab4")
    if match != "全試合合計":
        pool = pool[pool["_match"] == match].copy()
        mine = mine[mine["_match"] == match].copy()
    mine = add_blasts_to_df(mine)
    view_mode = st.radio(
        "9分割図に表示する状況",
        ["全状況", "0,1ストライク", "2ストライク"],
        horizontal=True,
        key="game_view_mode",
    )
    metrics = _get_valid_metrics(mine)
    if "game_open_metric" not in st.session_state:
        st.session_state["game_open_metric"] = None
    st.subheader("指標一覧")
    st.caption("各ブロックの「詳細」ボタンを押すと、その指標の9分割図が大きく表示されます。")
    cols_per_row = 3
    for i in range(0, len(metrics), cols_per_row):
        row_items = metrics[i : i + cols_per_row]
        row_cols = st.columns(cols_per_row, gap="medium")
        for col_ui, m_name in zip(row_cols, row_items):
            vals = _extract_metric_series(mine, m_name).dropna()
            fmt = _metric_fmt(m_name)
            unit_suffix = "%" if "ミート力" in m_name else ""
            is_time = _is_smaller_better(m_name)
            avg_txt = f"{vals.mean():{fmt}}{unit_suffix}" if not vals.empty else "-"
            max_txt = (
                f"{(vals.min() if is_time else vals.max()):{fmt}}{unit_suffix}"
                if not vals.empty
                else "-"
            )
            team_avg, rank, total_p = _compute_team_rank_info(
                pool,
                player_col,
                target_player,
                m_name,
                vals.mean() if not vals.empty else np.nan,
            )
            team_txt = f"{team_avg:{fmt}}{unit_suffix}" if team_avg is not None else "-"
            rank_txt = f"{rank}/{total_p}" if rank is not None else "-"
            is_open = st.session_state["game_open_metric"] == m_name
            with col_ui:
                st.markdown(
                    f"<div class='gm-block'>"
                    f"<div class='gm-block-title'>{_esc(m_name)}</div>"
                    f"<div class='gm-block-avg'>{_esc(avg_txt)}</div>"
                    f"<div class='gm-block-grid'>"
                    f"<div class='gm-stat'><small>{'MIN' if is_time else 'MAX'}</small><b>{_esc(max_txt)}</b></div>"
                    f"<div class='gm-stat'><small>チーム順</small><b>{_esc(rank_txt)}</b></div>"
                    f"<div class='gm-stat'><small>チーム平均</small><b>{_esc(team_txt)}</b></div>"
                    f"</div></div>",
                    unsafe_allow_html=True,
                )
                btn_lbl = "▲ 詳細を閉じる" if is_open else "▼ 詳細（9分割図を表示）"
                if st.button(btn_lbl, key=f"gm_btn_{m_name}", use_container_width=True):
                    st.session_state["game_open_metric"] = None if is_open else m_name
                    st.rerun()
        open_in_row = [m for m in row_items if st.session_state["game_open_metric"] == m]
        if open_in_row:
            m_open = open_in_row[0]
            st.markdown(
                f"<div class='zn-row one'>{_game_card_html(m_open, mine, pool, player_col, view_mode, hand=hand)}</div>",
                unsafe_allow_html=True,
            )
    with st.expander("📑 打席データを表で見る"):
        st.dataframe(
            mine.drop(columns=["_strike", "_day", "_match"]), use_container_width=True
        )


# =========================================================
# 📊 ミート力早見表（管理者限定）
# =========================================================
def render_admin_meat_table_tab(db_df, db_game, selected_year):
    st.title("📊 ミート力早見表（管理者限定）")
    st.caption(
        "1球ごとに「打球速度」「バットスピード」「投球速度」の3つが揃っている打球のみを対象に、"
        "比率 = 打球速度 ÷ (バットスピード × 1.23 + 投球速度 × 0.23) がしきい値超の打球と除外後のミート力を集計します。"
    )
    src_choice = st.radio(
        "対象データ",
        ["練習データ (data.csv)", "試合データ (game_data.csv)", "練習＋試合 合算"],
        horizontal=True,
        key="admin_meat_src",
    )
    dfs = []
    if (
        src_choice in ("練習データ (data.csv)", "練習＋試合 合算")
        and db_df is not None
        and not db_df.empty
    ):
        d_p = add_squared_up(db_df.copy())
        d_p["_source"] = "練習"
        dfs.append(d_p)
    if (
        src_choice in ("試合データ (game_data.csv)", "練習＋試合 合算")
        and db_game is not None
        and not db_game.empty
    ):
        d_g = add_squared_up(db_game.copy())
        d_g["_source"] = "試合"
        dfs.append(d_g)
    if not dfs:
        st.info(f"{selected_year}年の対象データがありません。")
        return
    combined = pd.concat(dfs, ignore_index=True)
    player_col = (
        "Player Name" if "Player Name" in combined.columns else combined.columns[-1]
    )
    exit_col = _resolve_col(combined.columns, "打球速度")
    bat_col = _resolve_col(combined.columns, "バットスピード")
    pitch_col = _resolve_col(combined.columns, "投球速度")
    if (
        not (exit_col and bat_col and pitch_col)
        or SQUARED_UP_RATIO not in combined.columns
    ):
        st.error("打球速度・バットスピード・投球速度の列が見つかりません。")
        return
    combined["_ev"] = _to_num(combined[exit_col])
    combined["_bat"] = _to_num(combined[bat_col])
    combined["_pitch"] = _to_num(combined[pitch_col])
    combined["_ratio"] = pd.to_numeric(combined[SQUARED_UP_RATIO], errors="coerce")
    combined["_sq"] = pd.to_numeric(combined[SQUARED_UP], errors="coerce")
    valid = combined.dropna(subset=[player_col, "_ratio", "_sq"]).copy()
    valid = valid[~valid[player_col].astype(str).str.contains("練習", na=False)]
    if valid.empty:
        st.info("3指標が揃っている有効打球データがありません。")
        return
    threshold = st.slider(
        "除外しきい値（比率 % 超）",
        min_value=100,
        max_value=150,
        value=110,
        step=1,
        key="admin_meat_thresh",
    )
    thresh_ratio = threshold / 100.0
    valid["_over"] = valid["_ratio"] > thresh_ratio
    valid["_ge_85"] = valid["_ratio"] >= 0.85
    valid["_ge_90"] = valid["_ratio"] >= 0.90
    valid["_ge_95"] = valid["_ratio"] >= 0.95
    rows = []
    for player in sort_players_by_number(
        valid[player_col].dropna().unique().tolist()
    ):
        grp = valid[valid[player_col] == player]
        total_n = len(grp)
        ge_85_n = int(grp["_ge_85"].sum())
        ge_90_n = int(grp["_ge_90"].sum())
        ge_95_n = int(grp["_ge_95"].sum())
        over_grp = grp[grp["_over"]]
        clean_grp = grp[~grp["_over"]]
        over_n = len(over_grp)
        over_pct = (over_n / total_n * 100.0) if total_n > 0 else np.nan
        before_meat = float(grp["_sq"].mean()) if total_n > 0 else np.nan
        after_meat = float(clean_grp["_sq"].mean()) if len(clean_grp) > 0 else np.nan
        diff_meat = (
            (after_meat - before_meat)
            if (pd.notna(after_meat) and pd.notna(before_meat))
            else np.nan
        )
        rows.append(
            {
                "選手": player,
                "有効打球数": total_n,
                "85%以上 件数": ge_85_n,
                "90%以上 件数": ge_90_n,
                "95%以上 件数": ge_95_n,
                f"{threshold}%超 件数": over_n,
                f"{threshold}%超 割合(%)": round(over_pct, 1)
                if pd.notna(over_pct)
                else None,
                "除外前 ミート力(%)": round(before_meat, 1)
                if pd.notna(before_meat)
                else None,
                "除外後 ミート力(%)": round(after_meat, 1)
                if pd.notna(after_meat)
                else None,
                "変化量(後-前)": round(diff_meat, 1)
                if pd.notna(diff_meat)
                else None,
                "最大比率(%)": round(float(grp["_ratio"].max() * 100.0), 1),
            }
        )
    summary_df = pd.DataFrame(rows)
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("有効打球数（3指標揃い）", f"{len(valid):,}")
    c2.metric("85%以上", f"{int(valid['_ge_85'].sum()):,}球")
    c3.metric("90%以上", f"{int(valid['_ge_90'].sum()):,}球")
    c4.metric("95%以上", f"{int(valid['_ge_95'].sum()):,}球")
    c5.metric(
        f"{threshold}%超 打球数",
        f"{int(valid['_over'].sum()):,} ({valid['_over'].mean() * 100:.1f}%)",
    )
    clean_all = valid[~valid["_over"]]
    c6.metric(
        "除外後 全体ミート力",
        f"{clean_all['_sq'].mean():.1f}%" if not clean_all.empty else "-",
    )
    st.dataframe(summary_df, use_container_width=True, hide_index=True)
    st.download_button(
        "早見表CSVをダウンロード",
        data=summary_df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"meat_power_summary_{selected_year}_{threshold}pct.csv",
        mime="text/csv",
    )
    with st.expander(f"{threshold}%超になった打球の内訳を確認・削除"):
        over_view = valid[valid["_over"]].copy()
        if over_view.empty:
            st.info(f"{threshold}%超の打球はありません。")
        else:
            over_view["比率(%)"] = (over_view["_ratio"] * 100.0).round(1)
            over_view_sorted = over_view.sort_values(
                "比率(%)", ascending=False
            ).reset_index(drop=True)
            cols_show = [
                c
                for c in [
                    "DateTime",
                    "_source",
                    player_col,
                    exit_col,
                    bat_col,
                    pitch_col,
                    "比率(%)",
                ]
                if c in over_view_sorted.columns
            ]
            st.dataframe(
                over_view_sorted[cols_show],
                use_container_width=True,
                hide_index=True,
            )
            st.markdown("---")
            st.markdown("##### 🗑️ 打球データを選択して削除（GitHubから完全削除）")
            options_map = {}
            for idx, row in over_view_sorted.iterrows():
                dt_str = str(row.get("DateTime", ""))
                src_str = str(row.get("_source", ""))
                pl_str = str(row.get(player_col, ""))
                ev_str = f"{row['_ev']:.1f}" if pd.notna(row["_ev"]) else "-"
                bat_str = f"{row['_bat']:.1f}" if pd.notna(row["_bat"]) else "-"
                pit_str = f"{row['_pitch']:.1f}" if pd.notna(row["_pitch"]) else "-"
                rat_str = f"{row['比率(%)']:.1f}%"
                label = (
                    f"[{idx + 1}] {src_str} | {dt_str} | {pl_str} | "
                    f"打球:{ev_str} / バット:{bat_str} / 投球:{pit_str} | 比率:{rat_str}"
                )
                options_map[label] = {
                    "source": src_str,
                    "datetime": dt_str,
                    "player": pl_str,
                    "ev": row["_ev"],
                    "bat": row["_bat"],
                    "pitch": row["_pitch"],
                }
            selected_to_del = st.multiselect(
                "削除する打球データを選択",
                list(options_map.keys()),
                key="admin_meat_del_select",
            )
            if selected_to_del and st.button(
                f"選択した {len(selected_to_del)} 件を完全に削除する",
                type="primary",
                key="admin_meat_del_btn",
            ):
                with st.spinner("GitHubから削除中..."):
                    practice_targets = [
                        options_map[l]
                        for l in selected_to_del
                        if options_map[l]["source"] == "練習"
                    ]
                    game_targets = [
                        options_map[l]
                        for l in selected_to_del
                        if options_map[l]["source"] == "試合"
                    ]

                    def _delete_from_csv(path, targets):
                        if not targets:
                            return True, 0, ""
                        full_df = load_data_from_github(path)
                        if full_df.empty:
                            return False, 0, f"{path} の読み込みに失敗しました。"
                        full_pcol = (
                            "Player Name"
                            if "Player Name" in full_df.columns
                            else full_df.columns[-1]
                        )
                        f_ev_col = _resolve_col(full_df.columns, "打球速度")
                        f_bat_col = _resolve_col(full_df.columns, "バットスピード")
                        f_pit_col = _resolve_col(full_df.columns, "投球速度")
                        keep_mask = pd.Series(True, index=full_df.index)
                        for t in targets:
                            match_m = (
                                full_df["DateTime"].astype(str) == t["datetime"]
                            ) & (full_df[full_pcol].astype(str) == t["player"])
                            if f_ev_col and pd.notna(t["ev"]):
                                match_m &= (
                                    _to_num(full_df[f_ev_col]).round(1)
                                    == round(float(t["ev"]), 1)
                                )
                            if f_bat_col and pd.notna(t["bat"]):
                                match_m &= (
                                    _to_num(full_df[f_bat_col]).round(1)
                                    == round(float(t["bat"]), 1)
                                )
                            if f_pit_col and pd.notna(t["pitch"]):
                                match_m &= (
                                    _to_num(full_df[f_pit_col]).round(1)
                                    == round(float(t["pitch"]), 1)
                                )
                            keep_mask &= ~match_m
                        removed_cnt = int((~keep_mask).sum())
                        if removed_cnt == 0:
                            return True, 0, ""
                        ok, msg = save_to_github(full_df[keep_mask].copy(), path)
                        return ok, removed_cnt, msg

                    ok_p, cnt_p, msg_p = _delete_from_csv(
                        GITHUB_FILE_PATH, practice_targets
                    )
                    ok_g, cnt_g, msg_g = _delete_from_csv(
                        GITHUB_GAME_FILE_PATH, game_targets
                    )
                    if ok_p and ok_g:
                        st.success(
                            f"✅ 合計 {cnt_p + cnt_g} 件（練習: {cnt_p}件 / 試合: {cnt_g}件）を削除しました。"
                        )
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        if not ok_p:
                            st.error(f"❌ 練習データの削除に失敗: {msg_p}")
                        if not ok_g:
                            st.error(f"❌ 試合データの削除に失敗: {msg_g}")


# --- アプリケーション本体 ---
st.set_page_config(
    page_title="TOYOTA BASEBALL", layout="wide", initial_sidebar_state="collapsed"
)
if "ok" not in st.session_state:
    st.session_state["ok"] = False
if "password" not in st.session_state:
    st.session_state["password"] = ""
if "login_player" not in st.session_state:
    st.session_state["login_player"] = None
if not st.session_state["ok"]:
    st.title("⚾️ TOYOTA BASEBALL CLUB")
    val = st.text_input("PASSWORD", type="password")
    if st.button("LOGIN"):
        if val in ["1189", "3335", ADMIN_PW] or val in PW_TO_PLAYER:
            st.session_state["ok"] = True
            st.session_state["password"] = val
            st.session_state["login_player"] = PW_TO_PLAYER.get(val)
            st.session_state["_shuffle_home_strip"] = True
            if st.session_state["login_player"]:
                st.session_state["_sel_player"] = st.session_state["login_player"]
                st.session_state["sidebar_personal_player"] = st.session_state[
                    "login_player"
                ]
                st.session_state["_sel_game_player"] = st.session_state["login_player"]
                st.session_state["sidebar_game_player"] = st.session_state[
                    "login_player"
                ]
            st.rerun()
        else:
            st.error("パスワードが正しくありません")
else:
    knn_model = load_knn_model()
    current_pw = st.session_state["password"]
    login_player = st.session_state.get("login_player")
    db_practice_raw = load_data_from_github(GITHUB_FILE_PATH)
    db_game_raw = load_data_from_github(GITHUB_GAME_FILE_PATH)
    db_practice_raw, db_game_raw = (
        add_squared_up(db_practice_raw),
        add_squared_up(db_game_raw),
    )
    st.markdown(NAV_CSS, unsafe_allow_html=True)
    with st.sidebar:
        selected_year = st.radio(
            "年度",
            ["2026", "2027"],
            horizontal=True,
            key="sidebar_year_select",
            label_visibility="collapsed",
        )
        st.markdown("### ⚾️ TOYOTA BASEBALL")
    db_practice = _filter_df_by_year(db_practice_raw, selected_year)
    db_game = _filter_df_by_year(db_game_raw, selected_year)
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
    if not db_df.empty:
        _pcol = "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
        db_df = db_df[~db_df[_pcol].astype(str).str.contains("練習", na=False)].copy()
    if not db_game.empty:
        _gcol = "Player Name" if "Player Name" in db_game.columns else db_game.columns[-1]
        db_game = db_game[
            ~db_game[_gcol].astype(str).str.contains("練習", na=False)
        ].copy()
    is_admin = current_pw == ADMIN_PW
    P_HOME, P_PERSONAL, P_COMPARE, P_REGISTER, P_GAME, P_MEAT_TABLE = (
        "🏠 ホーム",
        "👤 個人分析",
        "⚔️ 比較分析",
        "📝 データ登録",
        "🏟️ 試合分析",
        "📊 ミート力早見表",
    )
    PAGES = (
        [P_HOME, P_PERSONAL, P_COMPARE]
        + ([P_REGISTER, P_MEAT_TABLE] if is_admin else [])
        + [P_GAME]
    )
    existing_players_sb = []
    if not db_df.empty:
        player_col_sb = (
            "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
        )
        existing_players_sb = _order_players_with_login(
            db_df[player_col_sb].dropna().unique().tolist(), login_player
        )
    options_sb = (
        existing_players_sb
        if (login_player and existing_players_sb)
        else (["-- 選手を選択してください --"] + existing_players_sb)
    )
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
                resolved_player
                if resolved_player in options_sb
                else (options_sb[0] if options_sb else None)
            )
        st.session_state["p_view"] = "全項目一覧"
    if (
        "nav_page" not in st.session_state
        or st.session_state["nav_page"] not in PAGES
    ):
        st.session_state["nav_page"] = P_HOME
    if options_sb and (
        "sidebar_personal_player" not in st.session_state
        or st.session_state["sidebar_personal_player"] not in options_sb
    ):
        prev_sel = st.session_state.get("_sel_player") or login_player
        resolved_prev = (
            _resolve_player_option(prev_sel, options_sb) if prev_sel else None
        )
        st.session_state["sidebar_personal_player"] = (
            resolved_prev if resolved_prev in options_sb else options_sb[0]
        )
    selected_player = None
    with st.sidebar:
        if login_player:
            st.caption(f"ログイン中: **{login_player}**")
        page = st.radio(
            "メニュー", PAGES, key="nav_page", label_visibility="collapsed"
        )
        if page == P_PERSONAL and not db_df.empty and options_sb:
            chosen_sb = st.selectbox(
                "👤 分析する選手を選択",
                options_sb,
                key="sidebar_personal_player",
            )
            if chosen_sb != "-- 選手を選択してください --":
                selected_player = chosen_sb
                st.session_state["_sel_player"] = chosen_sb
            else:
                st.session_state["_sel_player"] = None
        if page == P_GAME and not db_game.empty:
            game_player_col = (
                "Player Name"
                if "Player Name" in db_game.columns
                else db_game.columns[-1]
            )
            game_players = _order_players_with_login(
                db_game[game_player_col].dropna().unique().tolist(), login_player
            )
            if game_players:
                if st.session_state.get("sidebar_game_player") not in game_players:
                    prev_game = st.session_state.get("_sel_game_player") or login_player
                    resolved_g = (
                        _resolve_player_option(prev_game, game_players)
                        if prev_game
                        else None
                    )
                    st.session_state["sidebar_game_player"] = (
                        resolved_g if resolved_g in game_players else game_players[0]
                    )
                target_game_player = st.selectbox(
                    "👤 分析する選手を選択", game_players, key="sidebar_game_player"
                )
                st.session_state["_sel_game_player"] = target_game_player
            else:
                target_game_player = None
        else:
            target_game_player = None
    if st.session_state.get("_last_nav_page") != page:
        st.session_state["_last_nav_page"] = page
        st.session_state["_shuffle_home_strip"] = True
    if page == P_HOME:
        render_home_tab(
            db_df, knn_model, is_admin=is_admin, login_player=login_player
        )
    if page == P_PERSONAL:
        st.title("🔵 個人別打撃分析")
        if db_df.empty:
            st.info(f"{selected_year}年の練習データがまだ登録されていません。")
        elif not selected_player:
            st.info(
                "左上の「☰」メニューを開き、サイドバーから選手を選択してください。"
            )
        else:
            player_col = (
                "Player Name" if "Player Name" in db_df.columns else db_df.columns[-1]
            )
            p_view = st.radio(
                "表示",
                ["全項目一覧", "コース別分析", "打球角度×速度マップ"],
                horizontal=True,
                key="p_view",
            )
            if p_view == "全項目一覧":
                render_player_overview(db_df, knn_model, selected_player, db_game=db_game)
            elif p_view == "コース別分析":
                render_player_course_grid(
                    db_df, knn_model, player_col, selected_player, is_admin=is_admin
                )
            elif p_view == "打球角度×速度マップ":
                render_player_angle_speed_tab(
                    db_df, knn_model, player_col, selected_player
                )
    if page == P_COMPARE:
        render_compare_tab(db_df, db_game, knn_model, login_player=login_player)
    if page == P_REGISTER:
        st.title("🔴 CSV登録")
        st.warning("⚠️ 「練習用データ」は練習タブへ、「試合用データ」は試合タブへ反映されます。")
        data_type = st.radio(
            "登録先を選択", ["練習用データ (data.csv)", "試合用データ (game_data.csv)"]
        )
        file = st.file_uploader("CSVファイルをアップロード", type="csv")
        if file:
            raw_df = pd.read_csv(file, header=None, dtype=str)
            header_idx = None
            for i in range(min(30, len(raw_df))):
                if "DateTime" in str(raw_df.iloc[i].values):
                    header_idx = i
                    break
            if header_idx is not None:
                df_new = raw_df.iloc[header_idx + 1 :].copy()
                df_new.columns = [
                    str(c).strip() for c in raw_df.iloc[header_idx].values
                ]
                df_new = df_new.dropna(subset=["DateTime"])
                if "練習用" in data_type:
                    df_new["スイング条件"] = (
                        raw_df.iloc[header_idx + 1 :, 20].values
                        if raw_df.shape[1] > 20
                        else "未設定"
                    )
                    file_path, current_db = GITHUB_FILE_PATH, db_practice_raw
                    player_val = st.selectbox(
                        "登録選手を選択",
                        [""] + sort_players_by_number(PLAYERS),
                    )
                    if st.button("GitHubに保存"):
                        if not player_val:
                            st.error("選手を選択してください。")
                        else:
                            df_new["Player Name"] = player_val
                            combined = pd.concat(
                                [current_db, df_new], ignore_index=True
                            ).drop_duplicates(
                                subset=["DateTime", "Player Name"], keep="last"
                            )
                            ok, msg = save_to_github(combined, file_path)
                            if ok:
                                st.success("保存成功！")
                                st.cache_data.clear()
                                st.rerun()
                            else:
                                st.error(msg)
                else:
                    file_path, current_db = GITHUB_GAME_FILE_PATH, db_game_raw
                    st.info("試合用CSVを全選手一括で登録します。")
                    col_o, col_p, col_s, col_c = (
                        df_new.columns[0],
                        df_new.columns[1],
                        df_new.columns[2],
                        df_new.columns[3],
                    )
                    opponent_name = st.text_input("対戦相手名を入力")
                    game_cat = st.selectbox("試合種別", ["OP戦", "公式戦"])
                    if st.button("試合データを一括保存"):
                        if not opponent_name:
                            st.error("対戦相手名を入力してください。")
                        else:
                            df_new[col_o] = opponent_name
                            df_new["試合区別"] = game_cat
                            df_new["Player Name"] = (
                                df_new[col_p]
                                .astype(str)
                                .apply(
                                    lambda x: next(
                                        (p for p in PLAYERS if p in x or x in p), x
                                    )
                                )
                            )
                            coords = df_new[col_c].apply(convert_course_to_coord)
                            df_new["StrikeZoneX"] = [c[0] for c in coords]
                            df_new["StrikeZoneY"] = [c[1] for c in coords]
                            combined = pd.concat(
                                [current_db, df_new], ignore_index=True
                            ).drop_duplicates(
                                subset=["DateTime", "Player Name"], keep="last"
                            )
                            ok, msg = save_to_github(combined, file_path)
                            if ok:
                                st.success(f"試合データ({game_cat})を保存しました！")
                                st.cache_data.clear()
                                st.rerun()
                            else:
                                st.error(msg)
    if page == P_MEAT_TABLE and is_admin:
        render_admin_meat_table_tab(db_practice, db_game, selected_year)
    if page == P_GAME:
        if db_game.empty:
            st.title("🏟️ 試合分析")
            st.info(f"{selected_year}年の試合データ (game_data.csv) が登録されていません。")
        elif not target_game_player:
            st.title("🏟️ 試合分析")
            st.info(
                "左上の「☰」メニューを開き、サイドバーから選手を選択してください。"
            )
        else:
            render_game_tab(db_game, knn_model, target_game_player)
