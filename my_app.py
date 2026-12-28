import base64
import datetime
import html as _html
import io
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
from urllib.parse import quote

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

# --- 選手別 育成シート定義 {選手: [(分類, [(目標, 現状の計算方法), ...]), ...]} ---
DEVELOPMENT_SHEETS = {
    "#1 熊田 任洋": [
        ("打撃", [("OPS1.000以上", "game:OPS"), ("バットスピード試合平均107km/h以上", "game_bat_speed_avg"),
                ("出塁率.500以上", "game:出塁率")]),
        ("守備", [("失策3以内", "game:失策数"), ("守備率99%以上", "game:守備率")]),
        ("走塁", [("盗塁10以上", "game:盗塁")]),
    ],
    "#2 逢澤 崚介": [
        ("攻撃", [("出塁率.500", "game:出塁率"), ("長打率.550", "game:長打率"), ("2スト出塁率.400以上", "game:2S出塁率"),
                ("アッパースイング度8~12度", "practice_upper_avg")]),
        ("守備", [("捕球ミス0", None), ("ショートスロー乱れ0", None)]),
        ("走塁", [("全試合盗塁企画数10回", "game:盗塁企画数"), ("決断シャッフルGO企画5回", None)]),
    ],
    "#3 三塚 武蔵": [
        ("攻撃", [("長打率.500", "game:長打率"), ("ワンショット率20%", "game:ワンショット率"),
                ("0,1S時スイングスピード平均116km/h", "game_01s_bat_speed_avg"), ("監督がサインを出せるようにする", None)]),
        ("守備", [("守備率99%以上", "game:守備率")]),
        ("走塁", [("盗塁タイム3.34秒", None)]),
    ],
    "#4 北村 祥治": [
        ("攻撃", [("2ストライク後出塁率.380", "game:2S出塁率")]),
        ("守備", [("守備率100%", "game:守備率"), ("球際率80%", "game:球際率")]),
    ],
    "#5 前田 健伸": [
        ("攻撃", [("OPS.900以上", "game:OPS"), ("長打率.500", "game:長打率"),
                ("2ストライク後出塁率.333", "game:2S出塁率"), ("ワンショット率15%以上", "game:ワンショット率")]),
        ("守備", [("年間守備率98.5%", "game:守備率")]),
    ],
    "#6 佐藤 勇基": [
        ("攻撃", [("OPS.800以上", "game:OPS"), ("1球BT70%以上", "game:1球BT")]),
        ("守備", [("年間守備率99.5%以上", "game:守備率"), ("球際捕球率80%以上", "game:球際率")]),
        ("走塁", [("インパクト主動2塁⇨ホーム6.6秒以下", None), ("動く前盗塁企画5", None)]),
    ],
    "#7 西村 友哉": [
        ("攻撃", [("出塁率.400以上", "game:出塁率"), ("2ストライク後出塁率.300", "game:2S出塁率")]),
        ("守備", [("全試合補殺率70%以上", "game:捕殺率")]),
        ("走塁", [("JABA10盗塁", "game:公式戦盗塁")]),
    ],
    "#8 和田 佳大": [
        ("攻撃", [("ワンショット率23%", "game:ワンショット率"), ("QAB60%", "game:QAB%")]),
        ("守備", [("守備率99.2%", "game:守備率")]),
        ("走塁", [("JABA盗塁数6個", "game:公式戦盗塁")]),
    ],
    "#9 今泉 颯太": [
        ("攻撃", [("長打率.500", "game:長打率"), ("2ストライク後出塁率.350", "game:2S出塁率"),
                ("得点圏打率.333", "game:得点圏打率")]),
        ("守備", [("失策3", "game:失策数"), ("送球ミス0", None)]),
        ("走塁", [("盗塁全試合10個以上", "game:盗塁"), ("20mTTタイム2.94以内", None)]),
    ],
    "#10 福井 章吾": [
        ("攻撃", [("QAB55%以上", "game:QAB%"), ("出塁率.350", "game:出塁率")]),
        ("守備", [("後逸率0.25%以下", "game:後逸率"), ("2塁送球60%以上", "game:2塁送球ストライク率"),
                ("盗塁阻止率60%以上", "game:盗塁阻止率")]),
    ],
    "#22 高祖 健輔": [
        ("攻撃", [("QAB55%以上", "game:QAB%")]),
        ("守備", [("後輩捕手の知識UP", None)]),
    ],
    "#23 箱山 遥人": [
        ("攻撃", [("OPS.680以上", "game:OPS"), ("ワンショット率15%以上", "game:ワンショット率"),
                ("2S後出塁率.330以上", "game:2S出塁率"), ("打球速度170km/h以上", "practice_ev_max")]),
        ("守備", [("盗塁阻止率60%以上", "game:盗塁阻止率"), ("ストライク率70%以上", "game:2塁送球ストライク率"),
                ("後逸率95%以上", "game:止|後逸率"), ("年間基礎練習2.5万球", None)]),
    ],
    "#27 小畑 尋規": [
        ("攻撃", [("AB打球率30%", "game:AB打球率")]),
        ("守備", [("守備率100%", "game:守備率")]),
    ],
}

# --- 選手写真（.devcontainer の「背番号 名前.png」。西村は2人いるため下の名前） ---
_PHOTO_URL = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/.devcontainer/"
_NO_PHOTO = ("#33 網谷 圭将", "#35 永濱 晃汰")
PLAYER_PHOTOS = {
    p: _PHOTO_URL + quote("{} {}.png".format(p.split()[0][1:], p.split()[2 if "西村" in p else 1]))
    for p in PLAYERS
    if p not in _NO_PHOTO
}

KMH_TO_MPH = 0.621
BLASTS_COL = "Blasts"
SQUARED_UP = "ミート力(Squared Up %)"
SQUARED_UP_RATIO = "_squared_up_ratio"
COND_COL = "スイング条件"
PERIOD_DAYS = {"最新7日分": 7, "最新30日分": 30, "全期間": None}
PERIODS = list(PERIOD_DAYS)
SPEED_COLS = ["打球速度", "ExitVelocity", "Exit Speed", "Ball Speed", "Exit_Speed"]
ANGLE_COLS = ["打球角度", "LaunchAngle", "Launch Angle", "Angle", "Launch_Angle"]
NO_PLAYER = "-- 選手を選択してください --"
NO_BAR = {"displayModeBar": False}

PW_TO_PLAYER = {PW + p.split()[0][1:]: p for p in PLAYERS}


# =========================================================
# 🔧 共通の部品
# =========================================================
def _esc(s):
    return _html.escape(str(s))


def _html_md(text):
    st.markdown(text, unsafe_allow_html=True)


def _player_number(name):
    """「#1 熊田 任洋」→「#1」"""
    m = re.match(r"#\d+", str(name or "").strip())
    return m.group() if m else ""


def _player_col(df):
    return "Player Name" if "Player Name" in df.columns else df.columns[-1]


def _filter_valid_players(player_list):
    """'練習' や空文字を選手リストから除外"""
    names = (str(p).strip() for p in player_list)
    return [s for s in names if s and s.lower() != "nan" and "練習" not in s]


def sort_players_by_number(player_list):
    return sorted(player_list, key=lambda s: int(_player_number(s)[1:] or 999))


def _is_login_player(name, login_player):
    if not login_player or not name:
        return False
    return name == login_player or _player_number(name) == _player_number(login_player) != ""


def _resolve_player_option(player, candidates):
    """候補の中の同じ選手（同じ背番号）の表記を返す。なければそのまま"""
    if player in candidates:
        return player
    return next((c for c in candidates if _is_login_player(c, player)), player)


def _order_players_with_login(player_list, login_player=None):
    """背番号順にしつつ、ログイン選手を先頭に配置"""
    names = sort_players_by_number(_filter_valid_players(player_list))
    return sorted(names, key=lambda p: not _is_login_player(p, login_player))


def _filter_df_by_year(df, year):
    if df is None or df.empty or "DateTime" not in df.columns:
        return pd.DataFrame() if df is None else df.copy()
    return df[df["DateTime"].astype(str).str.extract(r"(\d{4})")[0] == str(year)].copy()


def _day_str(df):
    return df["DateTime"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]


@st.cache_data(ttl=3600, show_spinner=False)
def _fetch_image(url):
    try:
        resp = requests.get(url, timeout=6)
        if resp.status_code == 200 and resp.content:
            return "data:image/png;base64," + base64.b64encode(resp.content).decode()
    except Exception:
        pass
    return ""


def _get_player_photo_url(player):
    return PLAYER_PHOTOS.get(_resolve_player_option(player, list(PLAYER_PHOTOS)), "")


def _player_photo(player):
    """選手写真（data URI）。未登録なら空文字"""
    url = _get_player_photo_url(player)
    return _fetch_image(url) if url else ""


def create_fallback_knn_model():
    def outcome(spd, ang):
        if spd >= 95 and 22 <= ang <= 35:
            return "HR"
        if spd >= 90 and 10 <= ang <= 25:
            return "2B" if spd >= 102 and ang >= 15 else "1B"
        if spd >= 75 and 10 <= ang <= 25:
            return "1B"
        return "2B" if spd >= 92 and 25 < ang <= 40 else "OUT"

    X = [[spd, ang] for spd in range(40, 120, 3) for ang in range(-20, 60, 2)]
    return KNeighborsClassifier(n_neighbors=15, weights="distance").fit(X, [outcome(*x) for x in X])


@st.cache_resource
def load_knn_model():
    try:
        model = joblib.load("xwoba_knn_model.pkl")
        check_is_fitted(model)
        return model
    except Exception:
        return create_fallback_knn_model()


def _resolve_col(columns, key):
    """key で始まる列、なければ key を含む列の名前を返す"""
    cols = [str(c) for c in columns]
    return next((c for c in cols if c.startswith(key)), next((c for c in cols if key in c), None))


def _first_col(df, names):
    return next((c for c in names if c in df.columns), None)


def _to_num(series):
    """単位（km/h・mph・°）を取り除いて数値にする"""
    text = series.astype(str).str.replace(r"km/h|kmh|mph|°", "", case=False, regex=True)
    return pd.to_numeric(text.str.strip(), errors="coerce")


def calculate_xwoba_xba_df(df, model):
    df["xwOBA"] = np.nan
    df["xBA"] = np.nan
    speed_col, angle_col = _first_col(df, SPEED_COLS), _first_col(df, ANGLE_COLS)
    if df.empty or not speed_col or not angle_col:
        return df
    speed, angle = _to_num(df[speed_col]), _to_num(df[angle_col])
    ok = (speed.notna() & angle.notna()).to_numpy()
    if not ok.any():
        return df
    try:
        probs = model.predict_proba(np.column_stack((speed[ok] * 0.621371, angle[ok])))
        classes = list(model.classes_)
        xba, xwoba = 0.0, 0.0
        for name, other in (("1B", "single"), ("2B", "double"), ("3B", "triple"), ("HR", "home_run")):
            hit = name if name in classes else other
            if hit in classes:
                p = probs[:, classes.index(hit)]
                xba, xwoba = xba + p, xwoba + p * WOBA_W[name]
        df.loc[ok, "xwOBA"] = xwoba
        df.loc[ok, "xBA"] = xba
    except Exception as e:
        st.error(f"⚠️ xwOBA/xBA の予測計算中にエラーが発生しました: {e}")
    return df


def _with_course_xy(df):
    """座標がないデータは「コース」の文字（内高めなど）から座標を作る"""
    if "StrikeZoneX" in df.columns or "コース" not in df.columns:
        return df

    def pick(words, other):
        return df["コース"].map(
            lambda c: None if pd.isna(c) else next((v for w, v in words if w in str(c)), other)
        )

    return df.assign(
        StrikeZoneX=pick((("内", -19.2), ("外", 19.2)), 0),
        StrikeZoneY=pick((("高め", 99.1), ("低め", 55.8)), 77.5),
    )


# --- GitHub の読み書き ---
def _github_api(path):
    return f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/contents/{path}"


def load_data_from_github(path):
    url = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/{path}?nocache={datetime.datetime.now().timestamp()}"
    try:
        df = pd.read_csv(url, dtype=str)
        df.columns = df.columns.str.strip()
        return df
    except Exception:
        return pd.DataFrame()


def fetch_github_csv(path):
    """GitHubの最新のCSV。未登録なら空、通信エラーなら例外（空と区別する）"""
    res = requests.get(
        _github_api(path),
        headers={"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.raw+json"},
        timeout=30,
    )
    if res.status_code == 404:
        return pd.DataFrame()
    if res.status_code != 200:
        raise RuntimeError(f"GitHubの読み込みエラー {res.status_code}")
    text = res.content.decode("utf-8-sig")
    if not text.strip():
        return pd.DataFrame()
    return pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)


def save_to_github(new_df, path):
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    res = requests.get(_github_api(path), headers=headers)
    save_df = new_df.apply(lambda c: c.astype(str).replace("nan", "").replace("NaT", ""))
    data = {
        "message": f"Update data {datetime.datetime.now()}",
        "content": base64.b64encode(save_df.to_csv(index=False).encode("utf-8-sig")).decode(),
    }
    sha = res.json().get("sha") if res.status_code == 200 else None
    if sha:
        data["sha"] = sha
    status = requests.put(_github_api(path), headers=headers, json=data).status_code
    return (True, "成功") if status in (200, 201) else (False, f"エラー {status}")


def delete_swings(path, targets):
    """(日時, 選手, {列名: 値}) に一致する行をCSVから削除し、(成功, 件数, メッセージ) を返す"""
    if not targets:
        return True, 0, ""
    df = load_data_from_github(path)
    if df.empty:
        return False, 0, f"{path} の読み込みに失敗しました。"
    drop = pd.Series(False, index=df.index)
    for day, player, values in targets:
        hit = (df["DateTime"].astype(str) == day) & (df[_player_col(df)].astype(str) == player)
        for key, v in values.items():
            col = _resolve_col(df.columns, key)
            if col and pd.notna(v):
                hit &= _to_num(df[col]).round(1) == round(float(v), 1)
        drop |= hit
    if not drop.any():
        return True, 0, ""
    ok, msg = save_to_github(df[~drop], path)
    return ok, int(drop.sum()), msg


# --- 色分け ---
C_RED = ("rgba(255, 0, 0, 0.9)", "white")
C_PINK = ("rgba(255, 182, 193, 0.9)", "black")
C_WHITE = ("rgba(255, 255, 255, 0.9)", "black")
C_SKY = ("rgba(173, 216, 230, 0.9)", "black")
C_BLUE = ("rgba(0, 0, 255, 0.9)", "white")
_UP = 1e-9  # 「〜を超えたら」の境目
# 赤・桃・白・水色になる下限（それ未満は青）
COLOR_STEPS = {
    "Blasts": (180, 165, 150, 135),
    "xwOBA": (0.360, 0.330, 0.300, 0.270),
    "xBA": (0.300, 0.270, 0.240, 0.210),
    "打球速度": (160 + _UP, 152 + _UP, 145, 140),
    "パワー": (4.5 + _UP, 4 + _UP, 3.5 + _UP, 3),
    "体の回転によるバットの加速の大きさ": (20 + _UP, 14 + _UP, 10 + _UP, 5 + _UP),
}
# アッパースイング度の (中心, 下限, 上限)。高め・真ん中・低めの順
UPPER_RANGES = [(6.5, 3.0, 10.0), (11.5, 8.0, 15.0), (15.0, 10.0, 20.0)]


def _lerp_rgb(c1, c2, t):
    t = float(np.clip(t, 0.0, 1.0))
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def _luminance(rgb):
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def _tint(t, base):
    """白から base（r・g・b）の色へ、t（0〜1）の濃さで近づけた色"""
    v = str(int(255 * (1 - t)))
    return "rgba({}, 0.9)".format(", ".join("255" if ch == base else v for ch in "rgb"))


def _range_tint(val, base, low, high):
    """理想範囲内は中心に近いほど赤、下回ると緑、上回ると青。(色, 濃さ)"""
    if val < low:
        t, ch = min((low - val) / 15.0, 1.0), "g"
    elif val > high:
        t, ch = min((val - high) / 15.0, 1.0), "b"
    else:
        t, ch = 1.0 - abs(val - base) / ((high - low) / 2), "r"
    return _tint(t, ch), t, ch


def get_color(val, metric, row_idx=None):
    """指標の値に応じた (背景色, 文字色)"""
    if val == 0 or pd.isna(val):
        return "rgba(255, 255, 255, 0.1)", "white"
    if "ミート力" in metric:  # 50%以下=青 → 65%=白 → 80%以上=赤
        end = (0, 0, 255) if val < 65 else (255, 0, 0)
        rgb = _lerp_rgb((255, 255, 255), end, abs(val - 65.0) / 15.0)
        return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.92)", "black" if _luminance(rgb) > 145 else "white"
    if any(m in metric for m in ("バット角度", "バットの角度", "打球方向", "飛距離")):
        return "#FFFFFF", "black"
    if "打球角度" in metric:
        color, t, ch = _range_tint(val, 15.0, 8.0, 22.0)
        return color, "white" if t > 0.5 and ch != "g" else "black"
    for key, limits in COLOR_STEPS.items():
        if key in metric:
            steps = zip(limits, (C_RED, C_PINK, C_WHITE, C_SKY))
            return next((c for limit, c in steps if val >= limit), C_BLUE)
    if "手の最大スピード" in metric:
        if val < 2.7:
            return "rgba(0, 128, 0, 0.9)", "white"
        if val < 3.0:
            return "rgba(144, 238, 144, 0.9)", "black"
        if val <= 3.2:
            t = max(0.0, 1.0 - abs(val - 3.1) / 0.1)
            return _tint(t, "r"), "white" if t > 0.5 else "black"
        return C_SKY if val <= 3.4 else C_BLUE
    if "アッパースイング度" in metric and row_idx is not None:
        return _range_tint(val, *UPPER_RANGES[row_idx])[0], "black"
    if "バットスピード" in metric:
        if val < 100:
            return C_BLUE
        t = float(np.clip((val - 110) / 10, 0.0, 1.0))
        return _tint(t, "r"), "black" if t < 0.6 else "white"
    if "スイング時間" in metric:
        steps = ((0.14, C_RED), (0.15, ("rgba(255, 180, 180, 0.9)", "black")), (0.16, C_WHITE),
                 (0.17, ("rgba(180, 180, 255, 0.9)", "black")))
        return next((c for limit, c in steps if val < limit), C_BLUE)
    t = min(abs(val - 105) / 30, 1.0)
    return _tint(t, "r" if val > 105 else "b"), "black" if t < 0.4 else "white"


# --- ミート力・Blasts・理想範囲 ---
def add_squared_up(df):
    """1球ごとに打球速度・バットスピード・投球速度が3つとも揃っている打球のみ計算。
    比率 >= 0.95 なら 100.0、未満なら 0.0 を格納し、平均で95%以上の割合(%)になる。"""
    if df is None or df.empty:
        return df
    cols = [_resolve_col(df.columns, k) for k in ("打球速度", "バットスピード", "投球速度")]
    if not all(cols):
        return df
    ev, bat, pitch = (_to_num(df[c]) for c in cols)
    valid = (ev > 0) & (bat > 0) & (pitch > 0)
    ratio = (ev / (bat * 1.23 + pitch * 0.23)).where(valid)
    is_sq = ((ratio >= 0.95) * 100.0).where(valid)
    df = df.copy()
    if SQUARED_UP in df.columns:
        df[SQUARED_UP] = is_sq
    else:
        df.insert(max(0, len(df.columns) - 1), SQUARED_UP, is_sq)
    df[SQUARED_UP_RATIO] = ratio
    return df


def compute_blasts_series(df, player_col=None):
    """Blasts ＝ 範囲内のミート力(平均%) ＋ バットスピード(mph)。player_col を渡すと選手ごとのミート力で計算
    例: ミート力85%・バットスピード104km/h -> 85 + 104 * 0.621 = 149.584"""
    bat_col = None if df is None else _resolve_col(df.columns, "バットスピード")
    if bat_col is None or SQUARED_UP not in df.columns:
        return pd.Series(np.nan, index=None if df is None else df.index, dtype=float)
    meat = _to_num(df[SQUARED_UP])
    meat = meat.groupby(df[player_col]).transform("mean") if player_col else meat.mean()
    return _to_num(df[bat_col]) * KMH_TO_MPH + meat


def add_blasts_to_df(df):
    if df is None or df.empty:
        return df
    return df.assign(**{BLASTS_COL: compute_blasts_series(df)})


def _zone_row(y):
    """高さの座標 → 0=高め・1=真ん中・2=低め"""
    return 0 if y > SZ_Y_TH2 else 1 if y > SZ_Y_TH1 else 2


def upper_hit_series(upper, zone_y):
    """アッパースイング度が高さごとの理想範囲に入っていれば1、外れていれば0"""
    zone_y = pd.to_numeric(zone_y, errors="coerce")
    ranges = np.array([UPPER_RANGES[_zone_row(y)] for y in zone_y]).reshape(-1, 3)
    hit = ((upper >= ranges[:, 1]) & (upper <= ranges[:, 2])).astype(float)
    return hit.where(upper.notna() & zone_y.notna())


def _zone_y(df):
    return df["StrikeZoneY"] if "StrikeZoneY" in df.columns else pd.Series(np.nan, index=df.index)


def latest_days(df, player_col, n_days, day_col=None, skip=0):
    """選手ごとに、データがある最新 n_days 日分（skip 日分を飛ばす）に絞る"""
    if df is None or df.empty or n_days is None:
        return df
    days = df[day_col] if day_col else pd.to_datetime(_day_str(df), errors="coerce")
    order = days.groupby(df[player_col]).rank(method="dense", ascending=False)
    return df[(order > skip) & (order <= skip + n_days)]


def _best(values, smaller):
    return values.min() if smaller else values.max()


def _pct(metric):
    return "%" if "ミート力" in metric else ""


def _is_smaller_better(name):
    return "時間" in str(name)


def leaderboard_html(rows, fmt, unit, mode, login_player=None, signed=False):
    """ランキング表。signed=True ならマイナスの値は棒を伸ばさない"""
    top = max((abs(r["value"]) for r in rows), default=0) or 1
    medal = {1: "🥇", 2: "🥈", 3: "🥉"}
    html = "<div class='lb'>"
    for r in rows:
        width = max(3, (r["value"] if signed else abs(r["value"])) / top * 100)
        is_me = _is_login_player(r["player"], login_player)
        cls = (f" p{r['rank']}" if r["rank"] <= 3 else "") + (" me" if is_me else "")
        me_badge = " <span class='lb-me-badge'>YOU</span>" if is_me else ""
        html += (
            f"<div class='lb-row{cls}'><div class='lb-rank'>{medal.get(r['rank'], r['rank'])}</div>"
            f"<div class='lb-main'><div class='lb-name'>{_esc(r['player'])}{me_badge}</div>"
            f"<div class='lb-bar'><i style='width:{width:.0f}%'></i></div></div>"
            f"<div class='lb-val'><small>{mode}</small><b>{r.get('txt') or format(r['value'], fmt)}</b> {unit}</div>"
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
# (列名のキー, 表示名, 小さいほど良いか, 小数桁, 単位)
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
HOME_KPI_STYLES = {
    "バットスピード": ("⚡", "linear-gradient(145deg,#1d4ed8,#0f172a)", "#60a5fa"),
    "スイング時間": ("⏱️", "linear-gradient(145deg,#0f766e,#0f172a)", "#2dd4bf"),
    "打球速度": ("🚀", "linear-gradient(145deg,#b91c1c,#0f172a)", "#f87171"),
    "xwOBA": ("🎯", "linear-gradient(145deg,#b45309,#0f172a)", "#fbbf24"),
}
HOME_KPI_LABELS = list(HOME_KPI_STYLES)
HOME_FIXED_TOP3 = ["バットスピード", SQUARED_UP, "打率"]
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


def _fmt_meta(v, m):
    return _fmt_val(v, m["digits"], m["unit"])


def _tidy_base(df, model):
    """練習データにxwOBA・Blastsを加えた表と、選手・日付・打撃条件だけの表を返す"""
    d = add_blasts_to_df(calculate_xwoba_xba_df(df.copy(), model))
    out = pd.DataFrame({"player": d[_player_col(d)].astype(str), "DayStr": _day_str(d)})
    out["Day"] = pd.to_datetime(out["DayStr"], errors="coerce")
    out["cond"] = _cond_series(d)
    out["_zoneY"] = pd.to_numeric(_zone_y(d), errors="coerce")
    keep = out["Day"].notna() & (out["player"] != "nan") & ~out["player"].str.contains("練習", na=False)
    return d[keep], out[keep].copy()


def _cond_series(df):
    if COND_COL not in df.columns:
        return pd.Series("未設定", index=df.index)
    return df[COND_COL].fillna("未設定").astype(str).str.strip()


@st.cache_data(show_spinner=False)
def prepare_home_data(df, _model):
    if df is None or df.empty:
        return pd.DataFrame(), {}
    d, tidy = _tidy_base(df, _model)
    meta = {}
    for key, label, smaller, digits, unit in HOME_METRICS:
        col = _resolve_col(d.columns, key)
        vals = _to_num(d[col]) if col else None
        if col and vals.notna().any():
            tidy[label] = vals
            meta[label] = dict(smaller=smaller, digits=digits, unit=unit)
    up_col = _resolve_col(d.columns, UPPER_KEY)
    if up_col:
        tidy["_upper_hit"] = upper_hit_series(_to_num(d[up_col]), tidy["_zoneY"])
    tidy["Week"] = tidy["Day"] - pd.to_timedelta(tidy["Day"].dt.weekday, unit="D")
    return tidy, meta


# 横並びの列では、一番高い枠にほかの枠の高さを合わせる
EQ_CARDS = (
    ":is(.hm-top,.hm-kpi-card,.ov-tile,.cb-zone,.gm-block,.cb-hero-card,"
    ".cb-best-rank-card,.eq-head)"
)
EQ_CSS = f"""
<style>
[data-testid="stColumn"]>[data-testid="stVerticalBlock"]{{height:100%}}
[data-testid="stColumn"] [data-testid="stElementContainer"]:has({EQ_CARDS}),
[data-testid="stColumn"] [data-testid="stElementContainer"] div:has({EQ_CARDS}){{
  flex:1 1 auto;display:flex;flex-direction:column}}
[data-testid="stColumn"] [data-testid="stElementContainer"] {EQ_CARDS}{{
  flex:1 1 auto;box-sizing:border-box}}
</style>
"""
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


def team_value(tidy, label):
    return tidy.groupby("player")[label].mean().mean() if not tidy.empty else np.nan


def find_records(tidy, meta, target_day):
    """target_day に自己ベストを更新した選手の一覧（チーム最高記録、伸び幅の順）"""
    today, prev = tidy[tidy["Day"] == target_day], tidy[tidy["Day"] < target_day]
    out = []
    for label, m in meta.items():
        agg, sign = ("min", -1) if m["smaller"] else ("max", 1)
        t = today.groupby("player")[label].agg(agg).dropna()
        p = prev.groupby("player")[label].agg(agg).dropna()
        for player, val in t.items():
            if player not in p.index:
                continue
            old = p[player]
            if (val - old) * sign <= 0 or round(val, m["digits"]) == round(old, m["digits"]):
                continue
            out.append(dict(player=player, label=label, new=val, old=old,
                            team=(val - _best(p, m["smaller"])) * sign > 0,
                            gain=abs(val - old) / abs(old) if old else 0))
    return sorted(out, key=lambda r: (not r["team"], -r["gain"]))


def top3_for(cur, label, meta, min_swings):
    is_upper = label == UPPER_KEY
    col, smaller = ("_upper_hit", False) if is_upper else (label, meta[label]["smaller"])
    g = cur.groupby("player")[col].agg(["mean", "count"])
    g = g[g["count"] >= min_swings]["mean"].sort_values(ascending=smaller).head(3)
    if is_upper:
        return [(p, f"{v * 100:.1f}%") for p, v in g.items()], "理想範囲への的中率"
    rows = [(p, _fmt_meta(v, meta[label])) for p, v in g.items()]
    return rows, "Average" + ("（小さいほど上位）" if smaller else "")


def top3_card(title, sub, rows, random_badge=False, login_player=None):
    badge = "<span class='hm-badge'>🎲 今日の注目指標</span>" if random_badge else ""
    body = ""
    for medal, (p, v) in zip("🥇🥈🥉", rows):
        style = me_tag = ""
        if _is_login_player(p, login_player):
            style = "background:rgba(56,189,248,.22);border-radius:6px;padding:5px 6px;border:1px solid #38bdf8;"
            me_tag = " <span class='hm-me-tag'>YOU</span>"
        body += (
            f"<div class='hm-row' style='{style}'><span>{medal} {_esc(p)}{me_tag}</span><b>{_esc(v)}</b></div>"
        )
    return (
        f"<div class='hm-card hm-top'><div class='hm-title'>{_esc(title)}{badge}</div>"
        f"<div class='hm-sub' style='margin-bottom:6px'>{_esc(sub)}</div>"
        f"{body or '''<div class='hm-sub'>対象データがありません</div>'''}</div>"
    )


def weekly_means(tidy, col, min_swings):
    """週×選手の平均（基準のn数を満たすものだけ）"""
    w = tidy.groupby(["Week", "player"])[col].agg(["mean", "count"])
    return w[(w["count"] >= max(1, min_swings))]["mean"]


def current_streak(tidy, label, smaller, min_swings):
    """週ごとの1位（2名以上いる週だけ）から、今の1位が何週続いているかを返す"""
    leaders = []
    for week, g in weekly_means(tidy, label, min_swings).groupby("Week"):
        if len(g) >= 2:
            top = g.idxmin() if smaller else g.idxmax()
            leaders.append((week, top[1], g[top]))
    if not leaders:
        return None
    player, weeks = leaders[-1][1], 0
    for _, p, _ in reversed(leaders):
        if p != player:
            break
        weeks += 1
    return dict(player=player, weeks=weeks, value=leaders[-1][2])


HOME_CSS = """
<style>
.hm-card{border-radius:14px;padding:14px 18px;margin:8px 0;color:#fff;
  box-shadow:0 2px 8px rgba(0,0,0,.25);line-height:1.5}
.hm-card .hm-title{font-size:.8rem;opacity:.9;letter-spacing:.04em}
.hm-card .hm-main{font-size:1.15rem;font-weight:700}
.hm-card .hm-sub{font-size:.85rem;opacity:.92}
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


def streak_card(label, s, meta, hot=True):
    head = f"🔥 {s['weeks']}週連続 1位！" if s["weeks"] >= 2 else "👑 今週の1位"
    return (
        f"<div class='hm-card {'hm-streak' if hot else 'hm-king'}'>"
        f"<div class='hm-title'>{_esc(label)}</div><div class='hm-main'>{_esc(s['player'])}</div>"
        f"<div class='hm-sub'>{head} 週Average {_fmt_meta(s['value'], meta[label])}</div></div>"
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
            f"<span class='hm-item'>{tag}{_esc(r['player'])} 【{_esc(r['label'])}】 {_fmt_meta(r['new'], m)}"
            f"<span class='hm-sub2'>（{_esc(day_label)} ／ これまで {_fmt_meta(r['old'], m)}）</span></span>"
        )
    for label, s in hot[:5]:
        items.append(
            f"<span class='hm-item'><span class='hm-tag hot'>🔥 {s['weeks']}週連続1位</span>"
            f"{_esc(s['player'])} 【{_esc(label)}】"
            f"<span class='hm-sub2'>（週Average {_fmt_meta(s['value'], meta[label])}）</span></span>"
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


def render_home_photo_strip(active_players, login_player=None):
    """選手写真を最大6人並べる（ログイン選手は必ず先頭。ページを開くたびに入れ替わる）"""
    candidates = [p for p in _filter_valid_players(active_players) if _get_player_photo_url(p)]
    candidates = candidates or list(PLAYER_PHOTOS)
    first = []
    if login_player and _get_player_photo_url(login_player):
        first = [_resolve_player_option(login_player, candidates)]
    others = [p for p in candidates if p not in first]
    count = min(6, len(first + others))
    old = st.session_state.get("home_photo_strip") or []
    shuffle = st.session_state.pop("_shuffle_home_strip", False)
    strip = [p for p in old if p in first + others]
    if shuffle or len(strip) < count or not set(first) <= set(strip):
        for _ in range(8):  # 前回と同じ顔ぶれなら選び直す
            strip = first + random.sample(others, count - len(first))
            if set(strip) != set(old):
                break
        st.session_state["home_photo_strip"] = strip
    shown = [(p, uri) for p in strip[:count] if (uri := _player_photo(p))]
    if not shown:
        return
    with st.container(border=True):
        for idx, (col, (p, uri)) in enumerate(zip(st.columns(len(shown)), shown)):
            is_me = _is_login_player(p, login_player)
            me_tag = " <span class='hm-me-tag'>YOU</span>" if is_me else ""
            with col:
                _html_md(
                    f"<div class='hm-photo-tile{' me' if is_me else ''}'><img src='{uri}' alt='{_esc(p)}' />"
                    f"<div class='hm-photo-label'>{_esc(p)}{me_tag}</div></div>"
                )
                if st.button("個人分析へ", key=f"home_photo_btn_{idx}", use_container_width=True):
                    st.session_state["_pending_nav"] = ("👤 個人分析", p)
                    st.rerun()


def _kpi_card_html(cur, prv, label, m):
    now, old = team_value(cur, label), team_value(prv, label)
    icon, bg, accent = HOME_KPI_STYLES.get(
        label, ("📊", "linear-gradient(145deg,#243b55,#0f172a)", "#60a5fa")
    )
    cls, txt = "flat", "比較なし"
    if pd.notna(now) and pd.notna(old):
        diff = now - old
        txt = f"{'▼' if diff < 0 else '▲' if diff > 0 else '•'} {diff:+.{m['digits']}f}"
        if diff:
            cls = "good" if (diff < 0) == m["smaller"] else "bad"
    n_players = cur.dropna(subset=[label])["player"].nunique()
    return (
        f"<div class='hm-kpi-card' style='background:{bg};border-top:4px solid {accent}'>"
        f"<div class='hm-kpi-top'><span class='hm-kpi-label'>{_esc(label)}</span>"
        f"<span class='hm-kpi-icon'>{icon}</span></div>"
        f"<div class='hm-kpi-val'>{_esc(_fmt_meta(now, m))}</div>"
        f"<div class='hm-kpi-foot'><span class='hm-kpi-pill {cls}'>{_esc(txt)}</span>"
        f"<span class='hm-kpi-cnt'>{n_players}名集計</span></div></div>"
    )


def _render_home_full_ranking(db_df, model, sel_conds, period, min_sw, tables, login_player):
    """全選手のランキング（指標を選んで見る）"""
    data, metrics = prepare_overview_data(db_df, model)
    data = latest_days(data[data["cond"].isin(sel_conds)], "player", PERIOD_DAYS[period], day_col="Day")
    r1, r2 = st.columns([3, 2])
    label = r1.selectbox(
        "指標", list(GAME_RANKS) + metrics, index=len(GAME_RANKS), key="home_rank_metric",
        format_func=lambda x: f"【試合】{x}" if x in GAME_RANKS else x,
    )
    mode = r2.radio("順位の基準", ["Average", "Best"], horizontal=True, key="home_rank_mode")
    if label in GAME_RANKS:
        ranking, note = game_ranking(tables, label)
        st.caption(f"{note}（順位の基準の選択は練習の指標だけに使います）")
        if not ranking:
            st.info("条件を満たす試合データがありません。")
            return
        n_name = {"盗塁数": "企画", "守備率": "守備機会"}.get(label, "打席")
        rows = [
            dict(rank=1 + sum(o[2] != txt and o[1] > v for o in ranking), player=p, value=v, txt=txt,
                 sub=n_name, n=n)
            for p, v, txt, n in ranking
        ]
        _html_md(leaderboard_html(rows, ".3f", "", "SEASON", login_player, signed=label == "RE24"))
        return
    smaller, is_upper = _is_smaller_better(label), UPPER_KEY in label
    no_best = any(k in label for k in OV_NO_BEST)
    if mode == "Best" and no_best:
        st.caption("角度・方向の指標はBestを決められないため、Averageで表示しています。")
        mode = "Average"
    g = data.groupby("player")[label].agg(["mean", "min", "max", "count"])
    g = g[g["count"] >= max(1, min_sw)]
    if g.empty:
        st.info("この期間に基準のn数を満たす選手がいません。")
        return
    fmt, unit = f".{_ov_fmt(label)}f", _pct(label)
    best = g["min"] if smaller else g["max"]
    if is_upper:
        hit = upper_hit_series(data[label], data["_zoneY"]).groupby(data["player"]).mean()
        value = (hit.reindex(g.index) * 100).dropna()
        fmt, unit, mode = ".1f", "%", "的中率"
    else:
        value = g["mean"] if mode == "Average" else best
    value = value.sort_values(ascending=smaller)
    ranks = value.rank(method="min", ascending=smaller).astype(int)

    def sub(p):
        if is_upper:
            return f"Average {g['mean'][p]:.1f}°"
        if no_best:
            return f"{g['min'][p]:{fmt}}〜{g['max'][p]:{fmt}}"
        return f"Average {g['mean'][p]:{fmt}}" if mode == "Best" else f"Best {best[p]:{fmt}}"

    rows = [dict(rank=ranks[p], player=p, value=v, sub=sub(p), n=int(g["count"][p])) for p, v in value.items()]
    _html_md(leaderboard_html(rows, fmt, unit, mode, login_player))


def _render_home_transition(tidy, meta, min_sw):
    st.subheader("Transition")
    st.caption("バットスピード・スイング時間・アッパースイング角度（理想範囲的中率）の週別推移です。")
    specs = [("バットスピード", "#FF4B4B"), ("スイング時間", "#10B981"), ("アッパースイング角度", "#F59E0B")]
    for ui, (title, color) in zip(st.columns(3), specs):
        is_upper = title == "アッパースイング角度"
        col = "_upper_hit" if is_upper else title
        with ui:
            st.markdown(f"**{title}**")
            if col not in tidy.columns:
                st.info("アッパースイング角度データがありません。" if is_upper else f"{title} のデータがありません。")
                continue
            weeks = weekly_means(tidy, col, min_sw).groupby("Week")
            if not len(weeks):
                st.info("推移を描けるデータがありません。")
                continue
            scale = 100 if is_upper else 1
            top = weeks.min() if not is_upper and meta[title]["smaller"] else weeks.max()
            fig = go.Figure()
            for name, y, line in (
                ("トップ(週Average)", top, dict(color=color, width=3)),
                ("Team Average", weeks.mean(), dict(color="#60A5FA", width=2.5, dash="dot")),
            ):
                fig.add_trace(go.Scatter(x=y.index, y=y * scale, name=name, line=line, mode="lines+markers"))
            fig.update_layout(
                height=280, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
                xaxis=dict(tickformat="%m月", hoverformat="%m/%d"),
                yaxis=dict(rangemode="tozero", ticksuffix="%" if is_upper else None),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
            )
            st.plotly_chart(fig, use_container_width=True, config=NO_BAR, key=f"home_tr_{title}")


def render_home_tab(db_df, model, is_admin=False, login_player=None, tables=None):
    _html_md(HOME_CSS + TICKER_CSS + LB_CSS + GD_CSS)
    has_players = not db_df.empty and "Player Name" in db_df.columns
    active = db_df["Player Name"].dropna().unique() if has_players else []
    render_home_photo_strip(active, login_player)
    _html_md("<div class='hm-hero-title'>Home</div>")
    if db_df.empty:
        st.info("該当年の練習データがまだ登録されていません。")
        render_home_game_section(tables, login_player)
        return
    tidy_all, meta = prepare_home_data(db_df, model)
    if tidy_all.empty or not meta:
        st.info("集計できる指標データがありません。")
        return

    def _norm(x):
        return unicodedata.normalize("NFKC", str(x)).strip().upper()

    conds = sorted(tidy_all["cond"].unique())
    sel_conds = [c for c in conds if _norm(c) in map(_norm, HOME_FIXED_CONDS)]
    period, min_sw = HOME_DEFAULT_PERIOD, HOME_MIN_SWINGS_DEFAULT
    if is_admin:
        with st.expander("⚙️ 管理者設定（選手には表示されません）"):
            c1, c2, c3 = st.columns([2, 3, 2])
            period = c1.selectbox("📅 集計期間", PERIODS, index=PERIODS.index(period), key="home_period")
            sel_conds = c2.multiselect("打撃条件", conds, default=sel_conds, key="home_conds")
            min_sw = int(c3.number_input(
                "ランキング最低n数", min_value=1, max_value=200, value=min_sw, key="home_minsw"
            ))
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
    latest_day, n_days = tidy["Day"].max(), PERIOD_DAYS[period]
    days_ago = (datetime.datetime.now(JST).date() - latest_day.date()).days
    cur = latest_days(tidy, "player", n_days, day_col="Day")
    prv = latest_days(tidy, "player", n_days, day_col="Day", skip=n_days) if n_days else tidy.iloc[:0]
    st.caption(
        f"最終データ日: {latest_day:%Y-%m-%d}（{'本日' if days_ago <= 0 else f'{days_ago}日前'}） ／ "
        f"対象選手 {tidy['player'].nunique()}名 ・ n={len(tidy)} ／ 期間は選手ごとのデータがある日で数えます"
    )
    streaks = {l: s for l, m in meta.items() if (s := current_streak(tidy, l, m["smaller"], min_sw))}
    hot = sorted(((l, s) for l, s in streaks.items() if s["weeks"] >= 2), key=lambda x: -x[1]["weeks"])
    day_label = "本日" if days_ago <= 0 else f"{latest_day:%m/%d}"
    ticker = build_ticker(find_records(tidy, meta, latest_day), hot, meta, day_label)
    if ticker:
        _html_md(ticker)
    st.subheader("Team Average")
    st.caption(f"チーム値＝選手ごとのAverageのAverage（{period}）。バッジは直前同期間との比較です。")
    kpis = [l for l in HOME_KPI_LABELS if l in meta] or list(meta)[:4]
    for col, label in zip(st.columns(len(kpis)), kpis):
        with col:
            _html_md(_kpi_card_html(cur, prv, label, meta[label]))
    st.subheader("Ranking")
    st.caption(
        f"集計期間: {period}（Averageで順位付け・n≧{min_sw}）。試合の指標はその年の全試合が対象です。"
        "右端は更新するたびに入れ替わるランダム指標です。"
    )
    fixed = [l for l in HOME_FIXED_TOP3 if l in meta or l in GAME_RANKS]
    pool = [l for l in meta if l not in fixed]
    if "_upper_hit" in tidy.columns:
        pool.append(UPPER_KEY)
    if tables and not tables["stats"].empty:
        pool += [l for l in GAME_RANKS if l not in fixed]
    rand = [l for l in st.session_state.get("home_random_labels", []) if l in pool]
    if not rand:
        rand = random.sample(pool, min(HOME_RANDOM_COUNT, len(pool)))
        st.session_state["home_random_labels"] = rand
    for col, label in zip(st.columns(max(1, len(fixed + rand))), fixed + rand):
        if label in GAME_RANKS:
            ranking, sub = game_ranking(tables, label)
            rows = [(p, txt) for p, _, txt, _ in ranking[:3]]
        else:
            rows, sub = top3_for(cur, label, meta, min_sw)
        with col:
            _html_md(top3_card(label, sub, rows, label in rand, login_player))
    with st.expander("📋 全選手のランキング（指標を選んで見る）"):
        _render_home_full_ranking(db_df, model, sel_conds, period, min_sw, tables, login_player)
    st.subheader("Topix")
    st.caption("週（月曜始まり）ごとのAverageで1位を判定。データのある週だけを数えます。")
    if hot:
        _html_md("".join(streak_card(l, s, meta) for l, s in hot))
    rest = "".join(streak_card(l, s, meta, False) for l, s in streaks.items() if s["weeks"] < 2)
    if rest:
        with st.expander("その他の指標の現在の1位", expanded=not hot):
            _html_md(rest)
    if not streaks:
        st.info("週ごとの1位を判定できるデータがまだ足りません（2名以上が基準のn数を満たした週が必要です）。")
    _render_home_transition(tidy, meta, min_sw)
    render_home_game_section(tables, login_player)


# =========================================================
# 📒 試合成績（1球ごとの試合詳細データ）
# =========================================================
TEAM_KEYWORD = "トヨタ"  # 「打者チーム」「投手チーム」にこの文字があれば自チーム
YEARS = ["2026", "2027"]
SWING_FROM_DETAIL_YEAR = 2027  # この年から試合スイングデータも試合詳細データから作る
GAME_TYPES = ["OP戦", "公式戦"]
ALL_GAMES = "全体"
# xwOBAの計算と同じ重み（四球・死球は一般的な係数）
WOBA_W = {"BB": 0.69, "HBP": 0.72, "1B": 0.88, "2B": 1.25, "3B": 1.58, "HR": 2.05}
GD_ID, GD_TYPE, GD_OPP = "試合ID", "試合種別", "対戦相手"
GD_REQUIRED = [
    "日付", "イニング", "表/裏", "投手名", "投手投げ手左右", "投手チーム", "打者名",
    "打者チーム", "走者得点圏", "走者状況", "アウトカウント", "ボールカウント",
    "ストライクカウント", "打者数", "球種", "球速", "投球コース", "ストライクゾーン", "投球結果",
    "盗塁有無", "打席結果", "打点数", "投球後アウトカウント", "タイムスタンプ", "捕手名",
    "第一捕球者", "捕球順", "作戦", "牽制先", "打球性質", "一塁走者名", "二塁走者名",
    "三塁走者名", "一塁手名", "二塁手名", "三塁手名", "遊撃手名", "左翼手名",
    "中堅手名", "右翼手名",
]
GD_FIELDERS = {
    1: "投手名", 2: "捕手名", 3: "一塁手名", 4: "二塁手名", 5: "三塁手名",
    6: "遊撃手名", 7: "左翼手名", 8: "中堅手名", 9: "右翼手名",
}
GD_POS_CHAR = {c: i + 1 for i, c in enumerate("投捕一二三遊左中右")}
# 失策は「遊失」のようにポジションの後ろに「失」（盗塁失敗は失策に含めない）
GD_ERROR_RE = re.compile(r"([投捕一二三遊左中右])(?:犠[打飛]?)?失")
# 投球コース番号 → (行: 0=上のボール球〜4=下のボール球, 列: 0=右打者の内側のボール球〜4=外側のボール球)
GD_COURSE_RC = {
    1: (1, 1), 2: (2, 1), 3: (3, 1), 4: (1, 2), 5: (2, 2), 6: (3, 2),
    7: (1, 3), 8: (2, 3), 9: (3, 3),
    10: (0, 0), 11: (1, 0), 12: (2, 0), 13: (3, 0), 14: (4, 0),
    15: (0, 1), 16: (4, 1), 17: (0, 2), 18: (4, 2), 19: (0, 3), 20: (4, 3),
    21: (0, 4), 22: (1, 4), 23: (2, 4), 24: (3, 4), 25: (4, 4),
}
# 投球位置の座標でのストライクゾーンの範囲（1マス57）
GD_ZONE_X0, GD_ZONE_X1, GD_ZONE_Y0, GD_ZONE_Y1, GD_CELL = 65, 236, 64, 235, 57
GD_COURSE_OPTIONS = [
    "内角高め", "真ん中高め", "外角高め", "内角真ん中", "ど真ん中", "外角真ん中",
    "内角低め", "真ん中低め", "外角低め",
    "ボール球：高め", "ボール球：低め", "ボール球：内角", "ボール球：外角",
]
GD_RUNNERS = {
    "走者なし": "000", "一塁": "100", "二塁": "020", "三塁": "003",
    "一・二塁": "120", "一・三塁": "103", "二・三塁": "023", "満塁": "123",
}
GD_SPEED_BANDS = [
    ("〜119km/h", 1, 120), ("120〜129km/h", 120, 130), ("130〜134km/h", 130, 135),
    ("135〜139km/h", 135, 140), ("140〜144km/h", 140, 145),
    ("145〜149km/h", 145, 150), ("150km/h〜", 150, 999),
]
GD_BASES = {"一塁走者名": 1, "二塁走者名": 2, "三塁走者名": 3}
GD_HITS = ["1B", "2B", "3B", "HR"]
GD_NOT_AB = ["", "BB", "IBB", "HBP", "SF", "SH", "CI"]
GD_SWINGS = ["空振り", "ファウル", "打球"]
GD_SWING_COLS = [
    "バットスピード (km/h)", "体の回転によるバットの加速の大きさ（初動） (G)",
    "オンプレーンの効率 (%)", "アッパースイング度 (°)", "体とバットの角度（構え） (°)",
    "体とバットの角度（インパクト） (°)", "バット角度 (°)", "パワー (kW)",
    "スイング時間 (秒)", "手の最大スピード (km/h)",
]
# 個人分析に出す成績
GD_MAIN_STATS = [
    "打数", "安打", "打率", "長打率", "出塁率", "OPS", "得点圏打率", "K%", "BB%",
    "RE24", "盗塁", "守備率",
]
# 試合分析に出す成績
GD_SWING_STATS = ["見逃し%", "空振り%", "ファール%", "スイング%", "SZ-スイング%", "BZ-スイング%",
                  "コンタクト%", "SZ-コンタクト%", "BZ-コンタクト%"]
GD_STAT_GROUPS = [
    ("打撃成績", ["出場試合数", "打席", "打数", "打点", "安打", "二塁打", "三塁打", "本塁打",
              "盗塁", "犠打", "犠飛", "四球", "死球", "三振"]),
    ("打撃指標", ["K%", "BB%", "BB/K", "打率", "得点圏打率", "長打率", "出塁率", "OPS", "wOBA",
              "RE24"]),
    ("スイング・選球", GD_SWING_STATS),
    ("走塁", ["盗塁企画数", "盗塁成功数", "盗塁成功率"]),
    ("守備", ["守備機会", "失策数", "守備率"]),
]
GD_RATE3 = {"打率", "得点圏打率", "長打率", "出塁率", "OPS", "wOBA", "守備率"}


def _nfkc(x):
    if x is None or (not isinstance(x, str) and pd.isna(x)):
        return ""
    s = unicodedata.normalize("NFKC", str(x)).strip()
    return "" if s.lower() in ("nan", "nat", "none") else s


def _gd_name_key(x):
    return re.sub(r"\s+", "", _nfkc(x))


GD_PLAYER_BY_KEY = {_gd_name_key(p): p for p in PLAYERS}
GD_PLAYER_BY_NAME = {re.sub(r"^#\d+", "", k): p for k, p in GD_PLAYER_BY_KEY.items()}


def _gd_player(x):
    """試合データの選手名をサイトの選手名にそろえる（空白の全角/半角の違いを吸収）"""
    key = _gd_name_key(x)
    name = re.sub(r"^#\d+", "", key)
    return GD_PLAYER_BY_KEY.get(key) or GD_PLAYER_BY_NAME.get(name, re.sub(r"\s+", " ", _nfkc(x)))


def _gd_num(series):
    s = series.map(_nfkc)
    pct = s.str.endswith("%")
    v = pd.to_numeric(
        s.str.replace("%", "", regex=False).str.replace(",", "", regex=False),
        errors="coerce",
    )
    return v.where(~pct, v / 100.0)


def _gd_datetime(series):
    s = series.map(_nfkc).str.replace(r"[年月]", "/", regex=True).str.replace("日", "")
    return pd.to_datetime(s, errors="coerce", format="mixed")


def _gd_result_text(result):
    """打席結果の表記をそろえる（投ギ野＝投犠野、投ギ失＝投犠失）"""
    return re.sub(r"[ギぎ]", "犠", _nfkc(result))


def _gd_classify(result):
    """打席結果の文字（右安・左２・空三振・中犠飛・投ギ野など）を種類に分ける"""
    s = _gd_result_text(result)
    if not s or "盗塁" in s:  # 盗塁の成否は打席の結果ではない
        return ""
    if "敬遠" in s or "故意" in s:
        return "IBB"
    if "四球" in s:
        return "BB"
    if "死球" in s:
        return "HBP"
    if "妨" in s:
        return "CI"
    if "振" in s:
        return "K"
    if "犠" in s:
        return "SF" if "飛" in s else "SH"
    if "本" in s:
        return "HR"
    if re.search(r"(三塁打|3|[左中右間線]三)$", s):
        return "3B"
    if re.search(r"(二塁打|2|[左中右間線]二)$", s):
        return "2B"
    if "安" in s or s.endswith("H"):
        return "1B"
    if GD_ERROR_RE.search(s):
        return "ROE"
    if re.search(r"野選|ゴ|飛|直|併|邪|封|フライ|ライナ", s):
        return "OUT"
    return "?"


def _gd_pitch_kind(result, batted, pa):
    s = _nfkc(result)
    if "空振" in s:
        return "空振り"
    if "ファ" in s:
        return "ファウル"
    if "見" in s:
        return "見逃し"
    if pa in ("1B", "2B", "3B", "HR", "SF", "SH", "ROE", "OUT") or (not s and batted):
        return "打球"
    return "ボール"


def read_game_file(file):
    """試合データ（Excel / CSV）を読み込み、全部の値を文字に統一した表を返す"""
    raw = file.getvalue()
    tables = []
    if file.name.lower().endswith((".xlsx", ".xlsm")):
        book = pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None, dtype=object)
        tables = list(book.values())
    else:
        for enc in ("utf-8-sig", "cp932", "utf-16"):
            try:
                text = raw.decode(enc)
            except UnicodeError:
                continue
            sep = "\t" if text.split("\n", 1)[0].count("\t") > 5 else ","
            tables = [
                pd.read_csv(io.StringIO(text), header=None, dtype=object, sep=sep)
            ]
            break
        else:
            raise ValueError("CSVの文字コードを読み取れませんでした。")
    for t in tables:
        for i in range(min(30, len(t))):
            head = [_nfkc(v) for v in t.iloc[i]]
            if "打者名" in head and "打席結果" in head:
                break
        else:
            continue
        original = [str(v).strip() if pd.notna(v) else "" for v in t.iloc[i]]
        lookup = {_nfkc(c): c for c in GD_REQUIRED + GD_SWING_COLS}
        cols = [lookup.get(_nfkc(c), c) for c in original]
        body = t.iloc[i + 1 :].copy()
        body.columns = cols
        body = body.loc[:, [bool(c) for c in cols]]
        body = body.loc[:, ~body.columns.duplicated()]
        missing = [c for c in GD_REQUIRED if c not in body.columns]
        if missing:
            raise ValueError("必要な列がありません: " + "、".join(missing))
        body = body[body["打者名"].map(_nfkc) != ""].reset_index(drop=True)
        if body.empty:
            raise ValueError("データの行がありません。")
        day = _gd_datetime(body["日付"])
        if day.isna().any():
            raise ValueError("「日付」を読み取れない行があります。")
        ts = _gd_datetime(body["タイムスタンプ"])

        def to_text(v):
            if v is None or pd.isna(v):
                return ""
            if isinstance(v, float) and v.is_integer():
                return str(int(v))
            return str(v).strip()

        body = body.map(to_text)
        body["日付"] = day.dt.strftime("%Y-%m-%d")
        body["タイムスタンプ"] = ts.dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")
        return body
    raise ValueError("見出しの行（「打者名」「打席結果」など）が見つかりませんでした。")


def game_file_summary(df):
    """1ファイル＝1試合として、日付・対戦相手を取り出す"""
    if df["日付"].nunique() != 1:
        raise ValueError("1つのファイルに複数の日付が入っています。1試合ずつのファイルにしてください。")
    teams = {_nfkc(t) for t in pd.concat([df["打者チーム"], df["投手チーム"]])} - {""}
    own = {t for t in teams if TEAM_KEYWORD in t}
    others = sorted(teams - own)
    if not own:
        raise ValueError(f"「{TEAM_KEYWORD}」のデータが入っていません。")
    if len(others) != 1:
        raise ValueError("対戦相手が1チームに決まりません: " + "、".join(others))
    return df["日付"].iloc[0], others[0]


# --- 管理者が手入力する育成データ ---
MANUAL_PATH = "manual_data.csv"
MANUAL_ITEMS = {
    "1球BT": "練習の1球BT。母数＝本数、達成数＝成功した数",
    "球際率": "球際の打球。母数＝球際の打球数、達成数＝捕球できた数",
    "捕殺率": "外野手のバックホーム。母数＝バックホームした数、達成数＝走者をアウトにした数",
}
MANUAL_COLS = ["日付", "player", "項目", "母数", "達成数"]


def fetch_manual_data():
    df = fetch_github_csv(MANUAL_PATH)
    if df.empty:
        return pd.DataFrame(columns=MANUAL_COLS)
    for c in ("母数", "達成数"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    return df[MANUAL_COLS]


@st.cache_resource(ttl=600, show_spinner=False)
def load_manual_data():
    return fetch_manual_data()


def _show_done(key):
    """保存後の再読み込みで、完了メッセージを1回だけ出す"""
    done = st.session_state.pop(key, None)
    if done:
        st.success(done)


def _next_round(key):
    """入力欄のキーに使う番号を進めて、入力欄を空に戻す"""
    st.session_state[key] = st.session_state.get(key, 0) + 1


def _show_errors(errors):
    for text in errors:
        st.error(text)
    st.warning("まだ保存していません。上の内容を直して、もう一度保存を押してください。")


def _date_in_year(ui, year, key):
    """選択中の年度の中だけで選べる日付欄"""
    first, last = datetime.date(int(year), 1, 1), datetime.date(int(year), 12, 31)
    today = datetime.datetime.now(JST).date()
    day = ui.date_input("日付", value=min(max(today, first), last), min_value=first, max_value=last, key=key)
    return day.strftime("%Y-%m-%d")


MANUAL_CSS = """
<style>
/* スマホでも「選手・母数・達成数」を1行に並べる */
[data-testid="stForm"] [data-testid="stColumn"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:.6rem}
[data-testid="stForm"] [data-testid="stColumn"] [data-testid="stColumn"]{min-width:0 !important}
[data-testid="stForm"] [data-testid="stColumn"] [data-testid="stColumn"] p{white-space:nowrap}
</style>
"""


def render_manual_input(year):
    """管理者用: 1球BT・球際率・捕殺率の入力"""
    st.title("✍️ 育成データ入力")
    st.caption("入力した数値は、その年の合計（達成数の合計 ÷ 母数の合計）で育成シートの「現状」に反映されます。")
    _show_done("mn_done")
    try:
        saved = load_manual_data()
    except Exception as e:
        st.error(f"入力済みデータを読み込めませんでした: {e}")
        return
    c1, c2 = st.columns(2)
    item = c1.radio("項目", list(MANUAL_ITEMS), horizontal=True, key="mn_item")
    day_s = _date_in_year(c2, year, f"mn_day_{year}")
    st.caption(MANUAL_ITEMS[item] + "。入力しない選手は空欄のままにしてください。")
    same = saved[(saved["日付"] == day_s) & (saved["項目"] == item)].set_index("player")
    names = sort_players_by_number(PLAYERS)
    _html_md(MANUAL_CSS)
    round_no = st.session_state.get("mn_round", 0)
    values = []

    def box(ui, player, label):
        key = f"mn_{item}_{day_s}_{round_no}_{player}_{label}"
        now = same[label].get(player)
        # value に渡すと空欄に戻せなくなるため、入力済みの数値は session_state で入れる
        if key not in st.session_state and now is not None:
            st.session_state[key] = int(now)
        return ui.number_input(
            f"{player} {label}", min_value=0, step=1, value=None,
            placeholder=label, label_visibility="collapsed", key=key,
        )

    # フォームに入れて、保存を押すまで再読み込みが起きないようにする（入力途中の数値が消えない）
    with st.form("mn_form", enter_to_submit=False):
        half = (len(names) + 1) // 2
        for ui, group in zip(st.columns(2, gap="large"), (names[:half], names[half:])):
            with ui:
                for p in group:
                    c_name, c_all, c_ok = st.columns([1.5, 1, 1], vertical_alignment="center")
                    c_name.markdown(f"**{_esc(p)}**")
                    values.append((p, box(c_all, p, "母数"), box(c_ok, p, "達成数")))
        pressed = st.form_submit_button(f"{day_s} の{item}を保存", type="primary")
    edited = pd.DataFrame(values, columns=["選手", "母数", "達成数"])
    if pressed:
        filled = edited[edited["母数"].notna() | edited["達成数"].notna()]
        full = filled.dropna()
        errors = [
            f"{text}: " + "、".join(bad["選手"])
            for text, bad in (
                ("母数と達成数の両方を入力してください", filled[filled.isna().any(axis=1)]),
                ("達成数が母数より多くなっています", full[full["達成数"] > full["母数"]]),
                ("母数は1以上で入力してください", full[full["母数"] == 0]),
            )
            if not bad.empty
        ]
        if errors:
            _show_errors(errors)
        elif full.empty and same.empty:
            st.warning("数値が入力されていません。")
        else:
            new = full.rename(columns={"選手": "player"}).assign(日付=day_s, 項目=item)[MANUAL_COLS]
            new = new.astype({"母数": int, "達成数": int})
            try:
                with st.spinner("GitHubに保存中..."):
                    old = fetch_manual_data()
                    old = old[~((old["日付"] == day_s) & (old["項目"] == item))]
                    merged = pd.concat([old, new], ignore_index=True).sort_values(["日付", "項目"])
                    ok, msg = save_to_github(merged, MANUAL_PATH)
                    if not ok:
                        raise RuntimeError(msg)
                    load_manual_data.clear()
            except Exception as e:
                st.error(f"保存に失敗しました: {e}")
            else:
                st.session_state["mn_done"] = f"✅ {day_s} の{item}を{len(new)}名分保存しました。"
                _next_round("mn_round")
                st.rerun()
    st.caption("同じ日付・同じ項目を開くと入力済みの数値が出ます。直すか空欄にして保存すると、上書き・削除できます。")
    st.subheader(f"{year}年の合計")
    cur = saved[saved["日付"].str[:4] == str(year)]
    if cur.empty:
        st.info("この年の入力はまだありません。")
        return
    total = cur[cur["項目"] == item].groupby("player", as_index=False).agg(
        母数=("母数", "sum"), 達成数=("達成数", "sum"), 入力日数=("日付", "nunique")
    )
    total["率"] = (total["達成数"] / total["母数"] * 100).map("{:.1f}%".format)
    total["_n"] = total["player"].map(lambda p: names.index(p) if p in names else 999)
    total = total.sort_values("_n").rename(columns={"player": "選手"})
    if total.empty:
        st.info(f"{item}の入力はまだありません。")
    else:
        st.dataframe(
            total[["選手", "母数", "達成数", "率", "入力日数"]],
            hide_index=True, use_container_width=True,
        )
    with st.expander("入力の履歴"):
        st.dataframe(
            cur.sort_values("日付", ascending=False).rename(columns={"player": "選手"}),
            hide_index=True, use_container_width=True,
        )


# --- 捕手の守備データ（管理者が試合ごとに手入力） ---
CATCHERS = ["#10 福井 章吾", "#22 高祖 健輔", "#23 箱山 遥人", "#27 小畑 尋規", "#39 柳 元珍"]
CATCHER_PATH = "catcher_data.csv"
CATCHER_TIMES = ["リリース", "捕球-捕球", "タッチ"]
CATCHER_NUMS = CATCHER_TIMES + ["ワンバン数", "止めた数"]
CATCHER_COLS = [GD_ID, "日付", GD_OPP, GD_TYPE, "player", "区分", "番号"] + CATCHER_TIMES + [
    "送球位置", "結果", "ワンバン数", "止めた数",
]
CT_INNING, CT_STEAL, CT_BLOCK = "イニング間", "盗塁企画", "ワンバン"


def fetch_catcher_data():
    df = fetch_github_csv(CATCHER_PATH)
    if df.empty:
        return pd.DataFrame(columns=CATCHER_COLS)
    for c in CATCHER_NUMS + ["番号"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[CATCHER_COLS]


@st.cache_resource(ttl=600, show_spinner=False)
def load_catcher_data():
    return fetch_catcher_data()


def calc_catcher_stats(tables, player):
    """捕手の守備成績（手入力した送球・ワンバンと、試合データのスタメン・失点から計算）"""
    def pick(name):
        t = tables.get(name)
        return t[t["player"] == player] if t is not None and not t.empty else None

    out, d = {}, pick("catcher")
    kinds = {
        k: None if d is None else d[d["区分"] == k] for k in (CT_INNING, CT_STEAL, CT_BLOCK)
    }
    for label in (CT_INNING, CT_STEAL):
        t = kinds[label]
        for c in CATCHER_TIMES:
            v = t[c].dropna() if t is not None else pd.Series(dtype=float)
            out[f"{label}|{c} Average"] = f"{v.mean():.2f}秒" if len(v) else None
            out[f"{label}|{c} 最速"] = f"{v.min():.2f}秒" if len(v) else None
            out[f"{label}|{c} n"] = len(v)

    def rate(hit, total):
        return hit / total if total else None

    steal, block, start = kinds[CT_STEAL], kinds[CT_BLOCK], pick("start")
    place = steal["送球位置"] if steal is not None else pd.Series(dtype=str)
    place = place[place.isin(["ストライク", "ボール"])]
    # 盗塁とそらした数は試合ごとに、入力があれば入力、なければ試合データの記録を使う
    attempts, missed, pitches = {}, {}, {}
    log = pick("catch")
    if log is not None:
        for gid, g in log.groupby(GD_ID):
            attempts[gid] = (int(g["sb"].sum() + g["cs"].sum()), int(g["cs"].sum()))
            missed[gid], pitches[gid] = int(g["pb"].sum()), int(g["pitch"].sum())
    if steal is not None:
        done = steal[steal["結果"].isin(["阻止", "セーフ"])]
        for gid, g in done.groupby(GD_ID):
            attempts[gid] = (len(g), int((g["結果"] == "阻止").sum()))
        for r in block.to_dict("records"):
            if r[GD_ID] in missed:
                missed[r[GD_ID]] = int(r["ワンバン数"] - r["止めた数"])
    n_try = sum(v[0] for v in attempts.values())
    n_out = sum(v[1] for v in attempts.values())
    balls = int(block["ワンバン数"].sum()) if block is not None else 0
    kept = int(block["止めた数"].sum()) if block is not None else 0
    n_start = len(start) if start is not None else 0
    out.update({
        "送球位置 n": len(place), "2塁|送球ストライク率": rate(int((place == "ストライク").sum()), len(place)),
        "盗塁企画数": n_try, "盗塁刺数": n_out, "盗塁阻止率": rate(n_out, n_try),
        "そらした率": rate(sum(missed.values()), sum(pitches.values())),
        "ワンバン数": balls, "止|後逸率": rate(kept, balls),
        "スタメン試合数": n_start,
        "3回まで無失点率": rate(int(start["clean"].sum()) if n_start else 0, n_start),
    })
    return out


def render_catcher_section(tables, player, game_id=None):
    """捕手だけに出す守備成績"""
    labels = [ALL_GAMES] + GAME_TYPES
    stats = [
        calc_catcher_stats(filter_game_tables(tables, g, game_id), player) for g in labels
    ]
    a = stats[0]
    tiles = [
        *(
            (f"{name} {title}", a[f"{kind}|捕球-捕球 {k}"], f"捕球-捕球 ／ n={a[f'{kind}|捕球-捕球 n']}")
            for name, kind in (("イニング間", CT_INNING), ("試合中", CT_STEAL))
            for title, k in (("平均送球タイム", "Average"), ("最速送球タイム", "最速"))
        ),
        ("盗塁阻止率", a["盗塁阻止率"], f"企画 {a['盗塁企画数']} ／ 刺 {a['盗塁刺数']}"),
        ("2塁送球ストライク率", a["2塁|送球ストライク率"], f"盗塁企画時 ／ n={a['送球位置 n']}"),
        ("後逸率", a["止|後逸率"], f"ワンバンを止めた割合 ／ n={a['ワンバン数']}"),
        ("3回まで無失点達成率", a["3回まで無失点率"], f"スタメン時のみ ／ n={a['スタメン試合数']}試合"),
    ]
    _html_md(
        "<div class='gs-group' style='font-size:1.25rem'>🧤 捕手の守備成績</div>"
        "<div class='gs-wrap'><div class='ct-tiles'>" + "".join(
            f"<div class='ct-tile'><span>{t}</span><b>{fmt_game_stat('率', v)}</b><small>{n}</small></div>"
            for t, v, n in tiles
        ) + "</div></div>"
    )
    times = [f"{c} {k}" for c in CATCHER_TIMES for k in ("Average", "最速")]
    groups = [
        ("イニング間の送球", [f"{CT_INNING}|{t}" for t in times]),
        ("試合中の送球", [f"{CT_STEAL}|{t}" for t in times]),
        ("守備", ["盗塁企画数", "盗塁刺数", "盗塁阻止率", "2塁|送球ストライク率", "止|後逸率", "ワンバン数",
                "3回まで無失点率", "スタメン試合数"]),
    ]
    _html_md(
        _game_stats_table_html(labels, stats, groups, [[g[0]] for g in groups])
    )


def render_catcher_input(year, tables):
    """管理者用: 捕手の守備データを試合ごとに入力"""
    st.title("🧤 捕手データ入力")
    st.caption("試合と捕手を選んで入力し、最後に保存を押してください。測っていない欄は空欄のままで大丈夫です。")
    _show_done("ct_done")
    try:
        saved = load_catcher_data()
    except Exception as e:
        st.error(f"入力済みデータを読み込めませんでした: {e}")
        return
    # 試合データを登録済みの試合と、捕手データだけ入力した試合の両方から選べる
    games = {}
    if not tables["games"].empty:
        for r in tables["games"].to_dict("records"):
            games[r[GD_ID]] = (r["日付"], r["対戦相手"], r["試合種別"])
    for r in saved[saved["日付"].str[:4] == str(year)].drop_duplicates(GD_ID).to_dict("records"):
        games.setdefault(r[GD_ID], (r["日付"], r[GD_OPP], r[GD_TYPE]))
    c1, c2 = st.columns([1, 2])
    player = c1.selectbox("捕手", CATCHERS, key="ct_player")
    other = "（一覧にない試合を入力）"

    def game_name(g):
        if g == other:
            return g
        day, opp, kind = games[g]
        no = f" 第{g.rsplit('_', 1)[1]}試合" if g.count("_") >= 2 else ""
        return f"{day} vs {opp}（{kind}）{no}"

    game_id = c2.selectbox("試合", sorted(games, reverse=True) + [other],
                           format_func=game_name, key=f"ct_game_{year}")
    if game_id == other:
        c1, c2, c3 = st.columns(3)
        day = _date_in_year(c1, year, f"ct_day_{year}")
        opp = c2.text_input("対戦相手", key="ct_opp").strip().replace("_", " ")
        kind = c3.selectbox("試合種別", GAME_TYPES, key="ct_type")
        if not opp:
            st.info("対戦相手を入力すると、入力欄が出ます。試合データを登録するときの相手名と同じにしてください。")
            return
        game_id = f"{day}_{opp}"
    else:
        day, opp, kind = games[game_id]
    mine = saved[(saved[GD_ID] == game_id) & (saved["player"] == player)]
    before = {
        (k, int(r["番号"])): r
        for k in (CT_INNING, CT_STEAL, CT_BLOCK)
        for r in mine[mine["区分"] == k].to_dict("records")
    }
    prefix = f"ct_{game_id}_{player}_{st.session_state.get('ct_round', 0)}"
    n_saved = max([n for k, n in before if k == CT_STEAL], default=0)
    rows_n = st.number_input(
        "盗塁を企画された数（入力欄の数）", min_value=0, max_value=20, value=max(n_saved, 3),
        step=1, key=f"{prefix}_rows",
    )
    _html_md(CATCHER_CSS)

    def preset(key, kind_, no, col):
        old = before.get((kind_, no))
        if key not in st.session_state and old is not None:
            v = old[col]
            if isinstance(v, str):
                st.session_state[key] = v or None
            elif pd.notna(v):
                st.session_state[key] = int(v) if col in ("ワンバン数", "止めた数") else float(v)

    def time_box(ui, kind_, no, col):
        key = f"{prefix}_{kind_}_{no}_{col}"
        preset(key, kind_, no, col)
        return ui.number_input(
            f"{kind_}{no} {col}", min_value=0.0, max_value=9.99, step=0.01, format="%.2f",
            value=None, placeholder=col, label_visibility="collapsed", key=key,
        )

    def choice(ui, no, col, options):
        key = f"{prefix}_{CT_STEAL}_{no}_{col}"
        preset(key, CT_STEAL, no, col)
        return ui.selectbox(
            f"{CT_STEAL}{no} {col}", options, index=None, placeholder=col,
            label_visibility="collapsed", key=key,
        )

    def count_box(ui, col, label):
        key = f"{prefix}_{CT_BLOCK}_{col}"
        preset(key, CT_BLOCK, 1, col)
        return ui.number_input(label, min_value=0, step=1, value=None, key=key)

    new, errors = [], []
    with st.form("ct_form", enter_to_submit=False):
        st.markdown("##### ① イニング間の2塁送球タイム（秒）")
        st.caption("リリース＝捕球→リリース ／ 捕球-捕球＝捕球→二塁上で捕球 ／ タッチ＝捕球→タッチ")
        inning = []
        for no in range(1, max([9] + [n for k, n in before if k == CT_INNING]) + 1):
            ui = st.columns([0.7, 1, 1, 1], vertical_alignment="center")
            ui[0].markdown(f"**{no}回**")
            inning.append((no, [time_box(u, CT_INNING, no, c) for u, c in zip(ui[1:], CATCHER_TIMES)]))
        st.markdown("##### ② 相手が盗塁を企画したとき")
        steals = []
        for no in range(1, int(rows_n) + 1):
            ui = st.columns([0.7, 1, 1, 1, 1.1, 1.1], vertical_alignment="center")
            ui[0].markdown(f"**{no}つ目**")
            t = [time_box(u, CT_STEAL, no, c) for u, c in zip(ui[1:4], CATCHER_TIMES)]
            steals.append((no, t, choice(ui[4], no, "送球位置", ["ストライク", "ボール"]),
                           choice(ui[5], no, "結果", ["阻止", "セーフ"])))
        st.markdown("##### ③ ワンバン")
        b1, b2 = st.columns(2)
        balls = count_box(b1, "ワンバン数", "ワンバンの数")
        kept = count_box(b2, "止めた数", "後逸しなかった数")
        pressed = st.form_submit_button("この試合の捕手データを保存", type="primary")
    if pressed:
        base = {GD_ID: game_id, "日付": day, GD_OPP: opp, GD_TYPE: kind, "player": player}

        def check_times(name, t):
            have = [x for x in t if x is not None]
            if have != sorted(have) or len(set(have)) != len(have) or 0 in have:
                errors.append(f"{name}: タイムは リリース ＜ 捕球-捕球 ＜ タッチ の順に大きくなるはずです。")

        for no, t in inning:
            if any(x is not None for x in t):
                check_times(f"{no}回", t)
                new.append({**base, "区分": CT_INNING, "番号": no, **dict(zip(CATCHER_TIMES, t))})
        for no, t, place, result in steals:
            if any(x is not None for x in t) or place or result:
                check_times(f"盗塁{no}つ目", t)
                if not result:
                    errors.append(f"盗塁{no}つ目: 「阻止」か「セーフ」を選んでください。")
                new.append({**base, "区分": CT_STEAL, "番号": no, **dict(zip(CATCHER_TIMES, t)),
                            "送球位置": place or "", "結果": result or ""})
        if (balls is None) != (kept is None):
            errors.append("ワンバン: 「ワンバンの数」と「後逸しなかった数」の両方を入力してください。")
        elif balls is not None:
            if kept > balls:
                errors.append("ワンバン: 後逸しなかった数がワンバンの数より多くなっています。")
            new.append({**base, "区分": CT_BLOCK, "番号": 1, "ワンバン数": balls, "止めた数": kept})
        if errors:
            _show_errors(errors)
        elif not new and mine.empty:
            st.warning("数値が入力されていません。")
        else:
            try:
                with st.spinner("GitHubに保存中..."):
                    old = fetch_catcher_data()
                    old = old[~((old[GD_ID] == game_id) & (old["player"] == player))]
                    rows = old.to_dict("records") + new
                    df = pd.DataFrame(rows, columns=CATCHER_COLS)
                    for c in ("番号", "ワンバン数", "止めた数"):
                        df[c] = df[c].astype("Int64")
                    df = df.sort_values([GD_ID, "player", "区分", "番号"]).astype(object)
                    ok, msg = save_to_github(df.where(df.notna(), ""), CATCHER_PATH)
                    if not ok:
                        raise RuntimeError(msg)
                    load_catcher_data.clear()
            except Exception as e:
                st.error(f"保存に失敗しました: {e}")
            else:
                st.session_state["ct_done"] = (
                    f"✅ {day} vs {opp} の{player}のデータを"
                    + ("保存しました。" if new else "削除しました。")
                )
                _next_round("ct_round")
                st.rerun()
    st.caption("入力済みの試合を選ぶと数値が出ます。直して保存すれば上書き、すべて空欄にして保存すれば削除できます。")
    cur = saved[(saved["日付"].str[:4] == str(year)) & (saved["player"] == player)]
    if not cur.empty:
        with st.expander(f"{player} の入力済みデータ（{cur[GD_ID].nunique()}試合）"):
            st.dataframe(
                cur.drop(columns=[GD_ID, "player"]).sort_values("日付", ascending=False),
                hide_index=True, use_container_width=True,
            )


CATCHER_CSS = """
<style>
[data-testid="stForm"] p{white-space:nowrap}
[data-testid="stForm"] [data-testid="stCaptionContainer"] p{white-space:normal}
@media (max-width:640px){
  [data-testid="stForm"] [data-testid="stHorizontalBlock"]{gap:.4rem}
  [data-testid="stForm"] [data-testid="stHorizontalBlock"]:has(>:nth-child(4)){
    display:grid;grid-template-columns:3.4rem repeat(3,minmax(0,1fr))}
  [data-testid="stForm"] [data-testid="stHorizontalBlock"]:has(>:nth-child(4))>[data-testid="stColumn"]{
    width:auto !important;min-width:0 !important}
  [data-testid="stForm"] [data-testid="stHorizontalBlock"]>:nth-child(5){grid-column:2 / span 2}
  [data-testid="stForm"] [data-testid="stHorizontalBlock"]>:nth-child(6){grid-column:4 / span 1}
}
</style>
"""


def game_detail_path(year):
    return f"game_detail_{year}.csv"


def fetch_game_detail(year):
    return fetch_github_csv(game_detail_path(year))


def _gd_on_base(row):
    """{走者名: いる塁}"""
    return {_gd_player(row[c]): b for c, b in GD_BASES.items() if _nfkc(row[c])}


def _gd_runner_moves(row, nxt):
    """盗塁の行について (走者, 成功したか) を返す。次の1球の走者と見比べて判定する"""
    plan = _nfkc(row["作戦"])
    ok_mark = "成功" in plan
    ng_mark = bool(re.search(r"盗塁(失敗|死|刺|アウト)", plan))
    if row["_kind"] == "打球" and not (ok_mark or ng_mark):
        return []
    before = {b: n for n, b in _gd_on_base(row).items()}
    if not before:
        return []
    good, bad = [], []
    if nxt is not None:
        after = _gd_on_base(nxt)
        for b, name in before.items():
            if name in after:
                if after[name] > b:
                    good.append(name)
            elif row["_outs_made"] > 0:
                bad.append(name)
            elif row["_runs"] > 0:
                good.append(name)
    if ok_mark and not ng_mark:
        bad = []
    if ng_mark and not ok_mark:
        good = []
    if not good and not bad and (ok_mark or ng_mark):
        # 回の最後の球などで次の球と比べられないとき
        lead = 1 if set(before) == {1, 3} else max(before)
        (good if ok_mark else bad).append(before[lead])
    return [(n, True) for n in good] + [(n, False) for n in bad]


def _gd_chain(row):
    """捕球順（6-3A など）を [(守備位置, 記号), ...] にする"""
    chain = []
    for tok in re.split(r"[-‐→>]", _nfkc(row["捕球順"]).upper().replace(".0", "")):
        m = re.search(r"\d", tok)
        if m:
            chain.append((int(m.group()), re.sub(r"[^A-Z]", "", tok)))
    return chain


def _gd_home_throw(row):
    """外野手のバックホームなら (守備位置, アウトにできたか)、違えば None"""
    chain = _gd_chain(row)
    if not chain or chain[0][0] not in (7, 8, 9):
        return None
    home = [mark for pos, mark in chain[1:] if pos == 2]
    if not home:
        return None
    return chain[0][0], bool(home[-1]) and row["_outs_made"] > 0


def _gd_is_advance(row, nxt):
    """進塁打: 打者がアウトになり、走者が1人もアウトにならず先の塁へ進んだ凡打"""
    if row["_pa"] != "OUT" or row["_outs_made"] != 1:
        return False
    before = _gd_on_base(row)
    if not before:
        return False
    if nxt is None:
        return row["_runs"] > 0
    after = _gd_on_base(nxt)
    if _gd_player(row["打者名"]) in after:
        return False
    gone = [n for n in before if n not in after]
    if len(gone) > row["_runs"]:
        return False
    return bool(gone) or any(after[n] > b for n, b in before.items() if n in after)


def _gd_fielding(row):
    """1球の守備記録を {守備位置: [刺殺, 補殺, 失策]} で返す"""
    rec = {}

    def add(pos, i):
        if pos in GD_FIELDERS:
            rec.setdefault(pos, [0, 0, 0])[i] += 1

    result, pa = _gd_result_text(row["打席結果"]), row["_pa"]
    chain = _gd_chain(row)
    first = pd.to_numeric(_nfkc(row["第一捕球者"]), errors="coerce")
    first = int(first) if pd.notna(first) else 0
    # 失策
    err = [p for p, s in chain if "E" in s]
    if pa == "CI" and "打" in result:
        err = err or [2]
    elif not err and GD_ERROR_RE.search(result):
        err = [GD_POS_CHAR[GD_ERROR_RE.search(result).group(1)]]
    for p in err:
        add(p, 2)
    # 刺殺・補殺
    outs = int(row["_outs_made"])
    if outs <= 0:
        return rec
    puts = [i for i, (_, s) in enumerate(chain) if s and "E" not in s][:outs]
    rest = outs - len(puts)
    if rest > 0 and pa == "K":
        add(2, 0)
    elif rest > 0 and not chain:
        if row["_kind"] == "打球":
            add(first, 0)
    elif rest > 0 and pa not in ("1B", "2B", "3B", "HR"):
        fly = pa == "SF" or re.search(r"飛|直|邪|フライ|ライナ", result)
        puts.append(0 if fly else len(chain) - 1)
    for i in puts:
        add(chain[i][0], 0)
    if puts:
        for p in {p for p, s in chain[: max(puts)] if "E" not in s}:
            add(p, 1)
    return rec


def build_game_tables(raw):
    """試合詳細データから、打者の全投球・盗塁・守備・出場の表を作る"""
    if raw is None or raw.empty:
        names = ("pitch", "steal", "field", "appear", "games", "catch", "opp", "opp_field", "stats",
                 "throw", "start")
        return {k: pd.DataFrame() for k in names}
    d = raw.reset_index(drop=True).copy()
    for new, col in {
        "_s": "ストライクカウント", "_b": "ボールカウント", "_o": "アウトカウント",
        "_o2": "投球後アウトカウント", "_inn": "イニング", "_speed": "球速",
        "_course": "投球コース", "_sz": "ストライクゾーン", "_risp": "走者得点圏",
        "_rbi": "打点数", "_sbflag": "盗塁有無", "_pick": "牽制先",
    }.items():
        d[new] = _gd_num(d[col]).fillna(0).astype(int)
    d["_runs"] = _gd_num(d["得点数"]).fillna(0) if "得点数" in d.columns else 0.0
    d["_outs_made"] = (d["_o2"] - d["_o"]).clip(lower=0)
    d["_runner"] = _gd_num(d["走者状況"]).fillna(0).astype(int).astype(str).str.zfill(3)
    d["_pa"] = d["打席結果"].map(_gd_classify)
    batted = d["打球性質"].map(_nfkc) != ""
    d["_kind"] = [
        _gd_pitch_kind(r, b, p) for r, b, p in zip(d["投球結果"], batted, d["_pa"])
    ]
    d["_ptype"] = d["球種"].map(_nfkc)
    d["_is_pitch"] = (
        (d["投球結果"].map(_nfkc) != "") | batted | (d["_ptype"] != "")
    ) & (d["_pick"] == 0)
    d["_phand"] = d["投手投げ手左右"].map(_nfkc)
    d["_bhand"] = (
        d["打者打席左右"].map(_nfkc) if "打者打席左右" in d.columns else ""
    )
    own_bat = d["打者チーム"].map(_nfkc).str.contains(TEAM_KEYWORD, regex=False)
    own_def = d["投手チーム"].map(_nfkc).str.contains(TEAM_KEYWORD, regex=False)
    d["player"] = np.where(own_bat, d["打者名"].map(_gd_player), "")
    rc = d["_course"].map(GD_COURSE_RC)
    d["_row"] = [v[0] if isinstance(v, tuple) else -1 for v in rc]
    col = np.array([v[1] if isinstance(v, tuple) else -1 for v in rc])
    # 列を「0=内角のボール球 〜 4=外角のボール球」にそろえる（左打者は左右反対）
    d["_col"] = np.where((d["_bhand"] == "左") & (col >= 0), 4 - col, col)

    # 投球位置は投手側から見た向きなので、左右を反転して捕手目線にする
    for new, name in {"_px": "投球位置x座標", "_py": "投球位置y座標",
                      "_hx": "打球位置x座標", "_hy": "打球位置y座標"}.items():
        d[new] = _gd_num(d[name]) if name in d.columns else np.nan
    d["_px"] = GD_ZONE_X0 + GD_ZONE_X1 - d["_px"]
    d["_rank"] = d["打球ランク"].map(_nfkc) if "打球ランク" in d.columns else ""
    d["_pb"] = _gd_num(d["捕逸有無"]).fillna(0) if "捕逸有無" in d.columns else 0
    d["_dir"] = d["打球方向"].map(_nfkc) if "打球方向" in d.columns else ""

    half = d.groupby([GD_ID, "_inn", "表/裏"], sort=False)
    has_next = half.cumcount(ascending=False) > 0
    # RE24用: いまの状況（走者＋アウト）、次の1球の状況（回が終われば空）、その回の残りの得点
    d["_state"] = d["_runner"] + d["_o"].astype(str)
    d["_state_next"] = half["_state"].shift(-1).fillna("")
    to_end = half["_runs"].transform(lambda v: v[::-1].cumsum()[::-1])
    d["_to_end"] = to_end.where(half["_o2"].transform("last") == 3)
    pa_id = d.groupby([GD_ID, "イニング", "表/裏", "打者数"], sort=False)["_is_pitch"]
    d["_np"] = pa_id.cumsum()
    if "打席内球数" in d.columns:
        d["_np"] = _gd_num(d["打席内球数"]).fillna(d["_np"])
    d["_ab_ball"] = d["_rank"].isin(["A", "B"]) & (d["_kind"].isin(["打球", "ファウル"]))
    advance, throws = np.zeros(len(d), dtype=bool), []
    steals, fields, appear, catch, opp_fields = [], [], set(), [], []
    rows = d.to_dict("records")
    for i, row in enumerate(rows):
        base = {GD_ID: row[GD_ID], GD_TYPE: row[GD_TYPE]}
        nxt = rows[i + 1] if has_next[i] else None
        advance[i] = _gd_is_advance(row, nxt)
        moves = []
        if row["_sbflag"] == 1 or "盗塁" in _nfkc(row["作戦"]):
            moves = _gd_runner_moves(row, nxt)
        throw = _gd_home_throw(row)
        if throw:
            name = _gd_player(row[GD_FIELDERS[throw[0]]]) if own_def[i] else ""
            throws.append({**base, "player": name, "ok": throw[1]})
        if own_bat[i]:
            for po, a, e in _gd_fielding(row).values():
                opp_fields.append({**base, "po": po, "a": a, "e": e})
            for c in ("打者名", *GD_BASES):
                appear.add((row[GD_ID], row[GD_TYPE], _gd_player(row[c])))
            steals += [{**row, "player": name, "_ok": ok} for name, ok in moves]
        if own_def[i]:
            catch.append({**base, "player": _gd_player(row["捕手名"]),
                          "pitch": int(row["_is_pitch"]), "pb": int(row["_pb"] == 1),
                          "sb": sum(ok for _, ok in moves),
                          "cs": sum(not ok for _, ok in moves)})
            for c in GD_FIELDERS.values():
                appear.add((row[GD_ID], row[GD_TYPE], _gd_player(row[c])))
            for pos, (po, a, e) in _gd_fielding(row).items():
                fields.append({**base, "player": _gd_player(row[GD_FIELDERS[pos]]),
                               "po": po, "a": a, "e": e})
    # スタメン捕手と、3回までの失点が0だったか
    starts = []
    for gid, g in d[own_def].groupby(GD_ID, sort=False):
        early = g[g["_inn"] <= 3]
        if early.empty:
            continue
        lost = early["_runs"].sum()
        for side, col in (("表", "投球後ビジター得点"), ("裏", "投球後ホーム得点")):
            if col in early.columns:
                pts = _gd_num(early[early["表/裏"].map(_nfkc) == side][col]).max()
                lost = max(lost, 0 if pd.isna(pts) else pts)
        starts.append({GD_ID: gid, GD_TYPE: g[GD_TYPE].iloc[0],
                       "player": _gd_player(g["捕手名"].iloc[0]), "clean": lost == 0})
    # QAB: 1打席で複数の条件を満たしても1と数える
    d["_advance"] = advance
    d["_qab"] = (d["_pa"] != "") & (
        d["_pa"].isin(GD_HITS + ["BB", "IBB", "HBP", "SH", "SF"])
        | (d["_pa"].isin(["OUT", "ROE"]) & d["_ab_ball"])
        | d["_advance"]
        | (d["_np"] >= 8)
    )
    games = (
        d.groupby(GD_ID, sort=False)
        .agg(日付=("日付", "first"), 対戦相手=(GD_OPP, "first"),
             試合種別=(GD_TYPE, "first"), 投球数=("_is_pitch", "sum"))
        .reset_index()
        .sort_values(GD_ID)
    )
    return dict(
        pitch=d[own_bat].copy(),
        steal=pd.DataFrame(steals, columns=list(d.columns) + ["_ok"]),
        field=pd.DataFrame(fields, columns=[GD_ID, GD_TYPE, "player", "po", "a", "e"]),
        appear=pd.DataFrame(
            sorted(a for a in appear if a[2]), columns=[GD_ID, GD_TYPE, "player"]
        ),
        games=games,
        opp=d[~own_bat].copy(),
        opp_field=pd.DataFrame(opp_fields, columns=[GD_ID, GD_TYPE, "po", "a", "e"]),
        stats=pd.DataFrame(),
        start=pd.DataFrame(starts, columns=[GD_ID, GD_TYPE, "player", "clean"]),
        throw=pd.DataFrame(throws, columns=[GD_ID, GD_TYPE, "player", "ok"]),
        catch=pd.DataFrame(
            catch, columns=[GD_ID, GD_TYPE, "player", "pitch", "pb", "sb", "cs"]
        ),
    )


def add_re24(tables, past=()):
    """トヨタの攻撃から24通り（走者状況×アウト）の得点期待値を作り、打席ごとのRE24を加える
    RE24 ＝ 打席後の得点期待値 − 打席前の得点期待値 ＋ その打席で入った得点"""
    p = tables["pitch"]
    if p.empty:
        return
    done = pd.concat([t[t["_pa"] != ""] for t in (*past, p) if not t.empty])
    # 3アウトまで進まなかった回（サヨナラなど）は「回の終わりまでの得点」が分からないため使わない
    re24 = done.groupby("_state")["_to_end"].agg(["mean", "count"])
    after = p["_state_next"].map(re24["mean"]).where(p["_state_next"] != "", 0.0)
    p["_re24"] = (after - p["_state"].map(re24["mean"]) + p["_runs"]).where(p["_pa"] != "")
    tables["re24"] = re24


@st.cache_resource(ttl=600, show_spinner="試合データを読み込み中...")
def load_game_tables(year):
    raw = fetch_game_detail(year)
    tables = build_game_tables(raw)
    # 得点期待値は、選んだ年までに登録されたトヨタの全攻撃から作る（年の始めでも値が安定する）
    add_re24(tables, [load_game_tables(y)[0]["pitch"] for y in YEARS if y < year])
    if not tables["appear"].empty:
        names = [p for p in PLAYERS if p in set(tables["appear"]["player"])]
        tables["stats"] = pd.DataFrame(
            [{"player": p, **calc_game_stats(tables, p)} for p in names]
        )
    return tables, swing_df_from_detail(raw)


def swing_df_from_detail(raw):
    """試合詳細データの中のスイングデータを、game_data.csv と同じ形の表にする"""
    if raw is None or raw.empty or "バットスピード (km/h)" not in raw.columns:
        return pd.DataFrame()
    own = raw["打者チーム"].map(_nfkc).str.contains(TEAM_KEYWORD, regex=False)
    d = raw[own & _gd_num(raw["バットスピード (km/h)"]).notna()].reset_index(drop=True)
    if d.empty:
        return pd.DataFrame()
    xs, ys = [-38.4, -19.2, 0.0, 19.2, 38.4], [120.8, 99.1, 77.5, 55.8, 34.0]
    x, y = [], []
    for c, hand in zip(_gd_num(d["投球コース"]), d.get("打者打席左右", [""] * len(d))):
        r, k = GD_COURSE_RC.get(c, (None, None))
        if r is not None and _nfkc(hand) == "左":
            k = 4 - k
        x.append(np.nan if r is None else xs[k])
        y.append(np.nan if r is None else ys[r])
    # 1列目=対戦相手、3列目=ストライク（game_data.csv と同じ並び）
    out = pd.DataFrame({
        "time_col": d[GD_OPP], "打席": d.get("打席", ""),
        "ストライク": d["ストライクカウント"], "球種": d["球種"],
        "投球速度": _gd_num(d["球速"]).where(lambda v: v > 0),
        "投球結果": d["投球結果"], "打席結果": d["打席結果"],
    })
    for c in GD_SWING_COLS:
        if c in d.columns:
            out[c] = _gd_num(d[c])
    for new, old in {"打球速度": "打球スピード (km/h)", "打球角度": "打球角度 (°)",
                     "飛距離": "推定飛距離 (m)"}.items():
        if old in d.columns and _gd_num(d[old]).notna().any():
            out[new] = _gd_num(d[old])
    out["試合区別"] = d[GD_TYPE]
    out["StrikeZoneX"], out["StrikeZoneY"] = x, y
    ts = d["タイムスタンプ"]
    out["DateTime"] = ts.where(ts.str[:10] == d["日付"], d["日付"] + " " + ts.str[11:])
    out["Player Name"] = d["打者名"].map(_gd_player)
    return out


def filter_game_tables(tables, game_type=ALL_GAMES, game_id=None):
    out = {}
    for k, t in tables.items():
        if not t.empty and GD_TYPE in t.columns:
            if game_type != ALL_GAMES:
                t = t[t[GD_TYPE] == game_type]
            if game_id:
                t = t[t[GD_ID] == game_id]
        out[k] = t
    return out


def _n_games(t):
    return t[GD_ID].nunique() if not t.empty else 0


def calc_game_stats(tables, player, cond=None):
    """選手（None ならチーム全体）の試合成績。cond は投球の表を受け取り、条件に合う行だけを返す関数"""
    def pick(name):
        t = tables[name]
        return t if t.empty or player is None else t[t["player"] == player]

    p, sb, f = pick("pitch"), pick("steal"), pick("field")
    if cond is not None:
        p, sb = (cond(t) if not t.empty else t for t in (p, sb))
    pa = p["_pa"] if not p.empty else pd.Series(dtype=str)
    n = pa[pa != ""].value_counts()

    def c(*keys):
        return int(sum(n.get(k, 0) for k in keys))

    def div(a, b):
        return a / b if b else None

    PA = int(n.sum())
    BB, HBP, SF, SH = c("BB", "IBB"), c("HBP"), c("SF"), c("SH")
    AB = PA - BB - HBP - SF - SH - c("CI")
    H1, H2, H3, HR = c("1B"), c("2B"), c("3B"), c("HR")
    H, K = H1 + H2 + H3 + HR, c("K")
    risp = p[p["_risp"] == 1]["_pa"] if not p.empty else pa
    r_ab, r_h = int((~risp.isin(GD_NOT_AB)).sum()), int(risp.isin(GD_HITS).sum())
    obp = div(H + BB + HBP, AB + BB + HBP + SF)
    slg = div(H1 + 2 * H2 + 3 * H3 + 4 * HR, AB)
    ops = obp + slg if obp is not None and slg is not None else None
    ubb = c("BB")
    woba = div(
        WOBA_W["BB"] * ubb + WOBA_W["HBP"] * HBP + WOBA_W["1B"] * H1
        + WOBA_W["2B"] * H2 + WOBA_W["3B"] * H3 + WOBA_W["HR"] * HR,
        AB + ubb + SF + HBP,
    )
    t = p[p["_is_pitch"]] if not p.empty else p
    kind = t["_kind"] if not t.empty else pd.Series(dtype=str)
    zone = t["_sz"] == 1 if not t.empty else pd.Series(dtype=bool)
    swing = kind.isin(GD_SWINGS)
    contact = kind.isin(["ファウル", "打球"])
    ok = int(sb["_ok"].astype(bool).sum()) if not sb.empty else 0
    po, a, e = (int(f[x].sum()) if not f.empty else 0 for x in ("po", "a", "e"))
    return {
        "出場試合数": _n_games(pick("appear")),
        "打席": PA, "打数": AB, "打点": int(p["_rbi"].sum()) if not p.empty else 0,
        "安打": H, "二塁打": H2, "三塁打": H3, "本塁打": HR, "盗塁": ok,
        "犠打": SH, "犠飛": SF, "四球": BB, "死球": HBP, "三振": K,
        "K%": div(K, PA), "BB%": div(BB, PA), "BB/K": div(BB, K),
        "打率": div(H, AB), "得点圏打率": div(r_h, r_ab), "長打率": slg,
        "出塁率": obp, "OPS": ops, "wOBA": woba,
        "RE24": float(p["_re24"].sum()) if PA and "_re24" in p.columns else None,
        "見逃し%": div(int((kind == "見逃し").sum()), len(t)),
        "空振り%": div(int((kind == "空振り").sum()), len(t)),
        "ファール%": div(int((kind == "ファウル").sum()), len(t)),
        "スイング%": div(int(swing.sum()), len(t)),
        "SZ-スイング%": div(int((swing & zone).sum()), int(zone.sum())),
        "BZ-スイング%": div(int((swing & ~zone).sum()), int((~zone).sum())),
        "コンタクト%": div(int(contact.sum()), int(swing.sum())),
        "SZ-コンタクト%": div(int((contact & zone).sum()), int((swing & zone).sum())),
        "BZ-コンタクト%": div(int((contact & ~zone).sum()), int((swing & ~zone).sum())),
        "盗塁企画数": len(sb), "盗塁成功数": ok, "盗塁成功率": div(ok, len(sb)),
        "守備機会": po + a + e, "失策数": e, "守備率": div(po + a, po + a + e),
        "_投球数": len(t), "_得点": float(p["_runs"].sum()) if not p.empty else 0.0,
    }


def calc_dev_stat(tables, player, key):
    """育成シートの目標に対する現状を (文字, 数値があるか) で返す"""
    none = ("数値なし", False)
    # 管理者が入力した数値があれば優先する
    manual = tables.get("manual") if tables else None
    if key in MANUAL_ITEMS and manual is not None and not manual.empty:
        m = manual[(manual["player"] == player) & (manual["項目"] == key)]
        if m["母数"].sum() > 0:
            return f"{m['達成数'].sum() / m['母数'].sum() * 100:.1f}%", True
    key = {"2塁送球ストライク率": "2塁|送球ストライク率"}.get(key, key)
    if key in ("2塁|送球ストライク率", "止|後逸率", "盗塁阻止率") and tables:
        v = calc_catcher_stats(tables, player)[key]
        if v is not None:
            return f"{v * 100:.1f}%", True
    if key == "後逸率" and tables:  # そらした数 ÷ 受けた投球数
        v = calc_catcher_stats(tables, player)["そらした率"]
        return (f"{v * 100:.2f}%", True) if v is not None else none
    if key in MANUAL_ITEMS and key != "捕殺率" or key in (
        "2塁|送球ストライク率", "止|後逸率", "盗塁阻止率", "後逸率"
    ):
        return none  # 入力でしか分からない項目
    if not tables or tables["appear"].empty:
        return none
    if key == "公式戦盗塁":
        tables, key = filter_game_tables(tables, "公式戦"), "盗塁"
    if player not in set(tables["appear"]["player"]):
        return none
    if key == "捕殺率":
        # セーフの送球が記録されていないファイルでは必ず100%になるため、記録がある年だけ計算する
        t = tables["throw"]
        if t.empty or t["ok"].all():
            return none
        t = t[t["player"] == player]
        return (f"{t['ok'].mean() * 100:.1f}%", True) if len(t) else none
    if key in ("ワンショット率", "QAB%"):
        t = tables["pitch"]
        t = t[t["player"] == player]
        if key == "QAB%":
            t = t[t["_pa"] != ""]
            hit = t["_qab"]
        else:
            t = t[t["_kind"].isin(GD_SWINGS) & (t["_s"] < 2)]
            hit = t["_ab_ball"]
        return (f"{hit.mean() * 100:.1f}%", True) if len(t) else none
    if key == "2S出塁率":
        v = calc_game_stats(tables, player, lambda t: t[t["_s"] == 2])["出塁率"]
        return (fmt_game_stat("出塁率", v), True) if v is not None else none
    if key == "AB打球率":
        t = tables["pitch"]
        t = t[(t["player"] == player) & (t["_pa"] != "") & (t["_kind"] == "打球")]
        return (f"{t['_rank'].isin(['A', 'B']).mean() * 100:.1f}%", True) if len(t) else none
    v = calc_game_stats(tables, player).get(key)
    if v is None:
        return none
    if key == "守備率":
        return f"{v * 100:.1f}%", True
    unit = {"盗塁": "個", "失策数": "個", "盗塁企画数": "回"}.get(key, "")
    return fmt_game_stat(key, v) + unit, True


def fmt_game_stat(name, v):
    if v is None:
        return "-"
    if isinstance(v, str):
        return v
    if name.startswith("RE24"):
        return f"{round(v, 2) + 0.0:+.2f}"
    if name in GD_RATE3:
        txt = f"{v:.3f}"
        return txt[1:] if txt.startswith("0.") else txt
    if name.endswith(("%", "率")):
        return f"{v * 100:.1f}%"
    return f"{v:.2f}" if name == "BB/K" else str(v)


GD_CSS = """
<style>
.gs-card{position:relative;height:580px;box-sizing:border-box;border-radius:14px;overflow:hidden;
  background:#0b1120;border:1px solid rgba(255,255,255,.16);box-shadow:0 4px 14px rgba(0,0,0,.3);
  color:#fff;display:flex;flex-direction:column;justify-content:flex-end}
.gs-card.elite{border:3px solid #ef4444;box-shadow:0 0 24px rgba(239,68,68,.65)}
.gs-photo{position:absolute;top:0;left:0;right:0;height:500px;background-size:cover;
  background-position:50% 0;background-repeat:no-repeat;
  -webkit-mask-image:linear-gradient(180deg,#000 70%,transparent);mask-image:linear-gradient(180deg,#000 70%,transparent)}
.gs-shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(11,17,32,0) 0%,
  rgba(11,17,32,.05) 30%,rgba(11,17,32,.62) 46%,rgba(11,17,32,.74) 100%)}
.gs-body{position:relative;padding:0 12px 10px}
.gs-name{font-size:1.1rem;font-weight:900;text-shadow:0 2px 6px #000}
.gs-note{font-size:.72rem;opacity:.85;margin-bottom:4px;text-shadow:0 1px 4px #000}
.gs-table{text-shadow:0 1px 3px #000;width:100%;border-collapse:collapse;font-size:.86rem;line-height:1.2;margin:0 !important}
.gs-table th,.gs-table td{border:0 !important;border-bottom:1px solid rgba(255,255,255,.16) !important;
  padding:4px 6px !important;text-align:right;color:#fff;font-variant-numeric:tabular-nums}
.gs-table th{font-size:.76rem;font-weight:800;color:#cbd5e1}
.gs-table th:first-child,.gs-table td:first-child{text-align:left;font-weight:700}
.gs-table td:nth-child(2){font-weight:900;color:#fde68a}
.gs-group{font-size:1rem;font-weight:800;margin:14px 0 6px}
.gs-wrap{container-type:inline-size}
.gs-panels{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:18px 0 10px}
.gs-panel{border-radius:14px;overflow:hidden;background:#0f172a;border:1px solid rgba(255,255,255,.16);
  display:grid;align-content:stretch}
.gs-detail{width:100%;height:100%;table-layout:fixed;border-collapse:collapse;margin:0 !important;color:#fff;
  font-size:1rem;font-variant-numeric:tabular-nums}
.gs-detail th,.gs-detail td{border:0 !important;padding:6px 0 !important;text-align:right;color:#fff;
  white-space:nowrap !important;word-break:keep-all;overflow-wrap:normal}
.gs-detail th{background:#7f1d1d;font-size:.86rem;font-weight:800}
.gs-detail th:first-child{font-size:1rem;width:40%}
.gs-detail th:last-child,.gs-detail td:last-child{padding-right:14px !important}
.gs-detail td{border-bottom:1px solid rgba(255,255,255,.12) !important}
.gs-detail tbody tr:nth-child(even){background:rgba(255,255,255,.04)}
.gs-detail th:first-child,.gs-detail td:first-child{text-align:left;font-weight:700;padding-left:14px !important}
.gs-detail td:nth-child(2){font-weight:900;color:#fde68a}
@container (max-width:1180px){.gs-panels{gap:10px}.gs-detail,.gs-detail th:first-child{font-size:.88rem}
  .gs-detail th{font-size:.78rem}.gs-detail th:first-child,.gs-detail td:first-child{padding-left:10px !important}
  .gs-detail th:last-child,.gs-detail td:last-child{padding-right:10px !important}}
@container (max-width:920px){.gs-panels{grid-template-columns:minmax(0,1fr)}
  .gs-detail,.gs-detail th:first-child{font-size:1rem}}
.ct-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:6px 0 0}
.ct-tile{border-radius:14px;padding:14px 16px;color:#fff;background:linear-gradient(150deg,#7f1d1d,#0f172a 72%);
  border:1px solid rgba(248,113,113,.4);display:flex;flex-direction:column;justify-content:space-between;gap:4px}
.ct-tile span{font-size:.95rem;font-weight:800}
.ct-tile b{font-size:2rem;font-weight:900;line-height:1.15;white-space:nowrap;font-variant-numeric:tabular-nums}
.ct-tile small{font-size:.78rem;color:#cbd5e1}
@container (max-width:920px){.ct-tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
.gs-detail.re-list th:first-child{width:42%}
.gs-detail.re-list td:nth-child(2),.gs-detail.re-matrix td:nth-child(2){color:#fff}
.gs-detail td.re-up,.gs-detail.re-list td.re-up:nth-child(2){color:#ff7b7b}
.gs-detail td.re-dn,.gs-detail.re-list td.re-dn:nth-child(2){color:#7ab8ff}
.gs-detail tr.re-avg{background:rgba(251,191,36,.18) !important}
.gs-detail tr.re-me{background:rgba(56,189,248,.28) !important}
.is-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:14px;margin:6px 0 12px}
.is-card{border-radius:14px;padding:14px 18px;color:#fff;background:linear-gradient(145deg,#1e3a8a,#0f172a 70%);
  border:1px solid rgba(96,165,250,.45);display:flex;flex-direction:column;gap:6px}
.is-title{font-size:1.12rem;font-weight:900}
.is-row{display:flex;align-items:baseline;gap:12px;white-space:nowrap}
.is-row b{font-size:1.9rem;font-weight:900;line-height:1.1;font-variant-numeric:tabular-nums}
.is-row span{font-size:.92rem;color:#cbd5e1}
.is-row i{font-style:normal;margin-left:auto;font-weight:800;color:#93c5fd}
.is-note{font-size:.84rem;color:#cbd5e1}
</style>
"""


def _render_stats_card_html(player, tables, is_elite=False):
    """個人分析: 写真を上に置き、下へ行くほど背景になる試合成績カード"""
    uri = _player_photo(player)
    img = f"<div class='gs-photo' style='background-image:url({uri})'></div>" if uri else ""
    has_data = bool(tables) and not tables["games"].empty
    labels = [ALL_GAMES] + GAME_TYPES
    if has_data:
        stats = [calc_game_stats(filter_game_tables(tables, g), player) for g in labels]
        note = "試合成績 ／ 出場 " + "・".join(
            f"{g} {s['出場試合数']}試合" for g, s in zip(labels, stats)
        )
    else:
        stats = [{k: None for k in GD_MAIN_STATS} for _ in labels]
        note = "試合成績 ／ この年の試合データは未登録です"
    rows = "".join(
        f"<tr><td>{'盗塁数' if k == '盗塁' else k}</td>"
        + "".join(f"<td>{fmt_game_stat(k, s[k])}</td>" for s in stats)
        + "</tr>"
        for k in GD_MAIN_STATS
    )
    head = "".join(f"<th>{g}</th>" for g in labels)
    return (
        f"<div class='gs-card{' elite' if is_elite else ''}'>{img}<div class='gs-shade'></div>"
        f"<div class='gs-body'><div class='gs-name'>{_esc(player)}"
        f"（{PLAYER_HANDS.get(player, '-')}打）</div><div class='gs-note'>{note}</div>"
        f"<table class='gs-table'><thead><tr><th></th>{head}</tr></thead>"
        f"<tbody>{rows}</tbody></table></div></div>"
    )


def _gd_course_mask(t, picks):
    m = pd.Series(False, index=t.index)
    r, c, ball = t["_row"], t["_col"], t["_sz"] != 1
    for i, label in enumerate(GD_COURSE_OPTIONS[:9]):
        if label in picks:
            m |= (r == i // 3 + 1) & (c == i % 3 + 1)
    for label, hit in zip(GD_COURSE_OPTIONS[9:], (r == 0, r == 4, c == 0, c == 4)):
        if label in picks:
            m |= hit & ball
    return m


GD_PLAYER_PANELS = [["打撃成績"], ["打撃指標", "走塁"], ["スイング・選球", "守備"]]


def _game_stats_table_html(labels, stats, groups=None, panels=None):
    """試合成績の表（全体・OP戦・公式戦の3列）"""
    head = "".join(f"<th>{g}</th>" for g in labels)

    def cell(title, k, s):
        if title == "1試合平均":
            v = s[k + "/試合"]
            return "-" if v is None else f"{v:.2f}"
        return fmt_game_stat(k, s[k])

    parts = {}
    for title, keys in groups or GD_STAT_GROUPS:
        body = "".join(
            f"<tr><td>{k.split('|')[-1]}</td>"
            + "".join(f"<td>{cell(title, k, s)}</td>" for s in stats)
            + "</tr>"
            for k in keys
        )
        parts[title] = (
            f"<table class='gs-detail'><thead><tr><th>{title}</th>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table>"
        )
    cols = panels or GD_PLAYER_PANELS
    return "<div class='gs-wrap'><div class='gs-panels'>" + "".join(
        "<div class='gs-panel'>" + "".join(parts[t] for t in c) + "</div>" for c in cols
    ) + "</div></div>"


# ホームのランキングに出す試合成績 {表示名: 成績の項目名}
GAME_RANKS = {
    "打率": "打率", "OPS": "OPS", "長打率": "長打率", "出塁率": "出塁率", "BB%": "BB%",
    "RE24": "RE24", "盗塁数": "盗塁", "守備率": "守備率",
}
RE24_TEAM = "RE24(選手平均)"
GD_TEAM_GROUPS = [
    ("打撃", ["打率", "出塁率", "長打率", "OPS", "得点圏打率", "wOBA", RE24_TEAM, "K%", "BB%", "BB/K"]),
    ("スイング・選球", GD_SWING_STATS),
    ("1試合平均", ["得点", "安打", "本塁打", "四球", "三振", "盗塁", "失策"]),
    ("守備・走塁", ["守備率", "盗塁成功率"]),
]
GD_TEAM_PANELS = [["打撃"], ["スイング・選球"], ["1試合平均", "守備・走塁"]]


def game_ranking(tables, label):
    """試合成績のランキング。(選手, 値, 表示, n) の上位順の一覧と、条件の説明を返す"""
    stats = tables.get("stats") if tables else None
    if stats is None or stats.empty:
        return [], "試合データ"
    key, n_games = GAME_RANKS[label], len(tables["games"])
    if label == "盗塁数":
        t, n_col, note = stats[stats["盗塁"] > 0], "盗塁企画数", "試合データ"
    elif label == "RE24":
        t, n_col, note = stats[stats["打席"] > 0], "打席", "試合データ・増やした得点の合計"
    elif label == "守備率":
        need = max(1, int(np.ceil(n_games * 0.5)))
        t, n_col = stats[stats["守備機会"] >= need], "守備機会"
        note = f"試合データ・守備機会{need}以上"
    else:
        need = max(1, n_games)
        t, n_col, note = stats[stats["打席"] >= need], "打席", f"試合データ・{need}打席以上"
    t = t.dropna(subset=[key]).sort_values([key, n_col], ascending=False)
    unit = "個" if label == "盗塁数" else ""
    return [
        (r["player"], float(r[key]), fmt_game_stat(key, r[key]) + unit, int(r[n_col]))
        for r in t.to_dict("records")
    ], note


def re24_by_player(tables):
    """打席に立った選手ごとのRE24の合計と打席数"""
    p = tables["pitch"]
    if p.empty or "_re24" not in p.columns:
        return pd.DataFrame(columns=["RE24", "打席"])
    return p[p["_pa"] != ""].groupby("player")["_re24"].agg(RE24="sum", 打席="size")


def calc_team_stats(tables):
    """チーム全体の成績と1試合平均"""
    s, n = calc_game_stats(tables, None), _n_games(tables["appear"])
    hitters = re24_by_player(tables)
    s[RE24_TEAM] = hitters["RE24"].mean() if len(hitters) else None
    for name, key in (("得点", "_得点"), ("安打", "安打"), ("本塁打", "本塁打"), ("四球", "四球"),
                      ("三振", "三振"), ("盗塁", "盗塁"), ("失策", "失策数")):
        s[name + "/試合"] = s[key] / n if n else None
    return s


def find_team_issues(tables):
    """相手チームとの比較と、チーム内の状況別の差から課題を取り出す（差が大きい順）"""
    if tables["pitch"].empty or tables["opp"].empty:
        return []
    none = pd.DataFrame()
    opp_tables = dict(pitch=tables["opp"], steal=none, field=tables["opp_field"], appear=none)
    own, opp = calc_game_stats(tables, None), calc_game_stats(opp_tables, None)
    two = lambda t: t[t["_s"] == 2]
    own["2S"], opp["2S"] = (
        calc_game_stats(x, None, two)["出塁率"] for x in (tables, opp_tables)
    )
    out = []
    # (項目, 見出し, 表示名, 高いほど悪いか, 課題とみなす差)
    for key, title, name, high_bad, step in (
        ("K%", "三振が多い", "K%", True, 0.03),
        ("BB%", "四球が少ない", "BB%", False, 0.02),
        ("出塁率", "出塁が少ない", "出塁率", False, 0.02),
        ("長打率", "長打が少ない", "長打率", False, 0.04),
        ("2S", "2ストライク後の粘り", "2ストライク後出塁率", False, 0.03),
        ("BZ-スイング%", "ボール球に手を出している", "BZ-スイング%", True, 0.03),
        ("コンタクト%", "スイングが当たっていない", "コンタクト%", False, 0.03),
        ("守備率", "守備のミス", "守備率", False, 0.01),
    ):
        a, b = own[key], opp[key]
        if a is None or b is None:
            continue
        gap = (a - b) if high_bad else (b - a)
        if gap >= step:
            f = "出塁率" if key == "2S" else key
            out.append(dict(title=title, name=name, value=fmt_game_stat(f, a),
                            base=f"相手 {fmt_game_stat(f, b)}", score=gap / step,
                            gap=_fmt_gap(f, a - b), note="対戦相手の打者との比較"
                            if key != "守備率" else "対戦相手の守備との比較"))
    p = tables["pitch"]
    done = p[p["_pa"] != ""]
    risp_ab = int((~done[done["_risp"] == 1]["_pa"].isin(GD_NOT_AB)).sum())
    if risp_ab >= 20 and own["打率"] - own["得点圏打率"] >= 0.03:
        gap = own["打率"] - own["得点圏打率"]
        out.append(dict(title="得点圏で打てていない", name="得点圏打率",
                        value=fmt_game_stat("打率", own["得点圏打率"]),
                        base=f"全体の打率 {fmt_game_stat('打率', own['打率'])}", score=gap / 0.03,
                        gap=_fmt_gap("打率", -gap), note=f"得点圏 n={risp_ab}打数"))
    splits = [(f"{h}投手", done["_phand"] == h) for h in ("右", "左")]
    splits += [(t, done["_ptype"] == t) for t in done["_ptype"].unique() if t]
    splits += [(n, (done["_speed"] >= lo) & (done["_speed"] < hi)) for n, lo, hi in GD_SPEED_BANDS]
    for name, m in splits:
        n = int(m.sum())
        if n < 30 or own["OPS"] is None:
            continue
        v = calc_game_stats({**tables, "pitch": done[m]}, None)["OPS"]
        if v is not None and own["OPS"] - v >= 0.08:
            out.append(dict(title=f"{name}を打てていない", name=f"{name}のOPS",
                            value=fmt_game_stat("OPS", v),
                            base=f"全体 {fmt_game_stat('OPS', own['OPS'])}",
                            score=(own["OPS"] - v) / 0.08, gap=_fmt_gap("OPS", v - own["OPS"]),
                            note=f"チーム全体のOPSとの比較 ／ n={n}打席"))
    return sorted(out, key=lambda x: -x["score"])[:6]


def _fmt_gap(name, v):
    if name in GD_RATE3:
        return f"{v:+.3f}".replace("0.", ".", 1)
    return f"{v * 100:+.1f}pt"


def render_re24_section(tables, login_player=None):
    """ホーム: 各選手のRE24とTeam Average、24通りの得点期待値"""
    total = re24_by_player(tables)
    if total.empty:
        return
    st.subheader("RE24")
    st.caption(
        "打席の前後で得点期待値がどれだけ変わったか（入った得点を含む）の合計です。＋なら平均より得点を増やし、"
        "−なら減らしています。Team Average は打席に立った選手1人あたりの平均です。"
    )
    labels = [ALL_GAMES] + GAME_TYPES
    by_type = [re24_by_player(filter_game_tables(tables, g))["RE24"] for g in labels]

    def table(head, body, cls=""):
        cells = "".join(f"<th>{h}</th>" for h in head)
        return (
            f"<div class='gs-panel'><table class='gs-detail {cls}'><thead><tr>{cells}</tr></thead>"
            f"<tbody>{body}</tbody></table></div>"
        )

    def value(v):
        if v is None or pd.isna(v):
            return "<td>-</td>"
        return f"<td class='{'re-up' if v >= 0.005 else 're-dn' if v <= -0.005 else ''}'>{fmt_game_stat('RE24', v)}</td>"

    rows = [
        f"<tr class='re-avg'><td>Team Average</td>{''.join(value(s.mean()) for s in by_type)}"
        f"<td>{total['打席'].mean():.0f}</td></tr>"
    ]
    for p, r in total.sort_values("RE24", ascending=False).iterrows():
        me = " class='re-me'" if _is_login_player(p, login_player) else ""
        rows.append(
            f"<tr{me}><td>{_esc(p)}</td>{''.join(value(s.get(p)) for s in by_type)}<td>{r['打席']:.0f}</td></tr>"
        )
    half, head = (len(rows) + 1) // 2, ["選手", *labels, "打席"]
    panels = [table(head, "".join(t), "re-list") for t in (rows[:half], rows[half:]) if t]
    re24 = tables["re24"]["mean"]
    matrix = "".join(
        f"<tr><td>{name}</td>"
        + "".join(f"<td>{re24[code + o]:.2f}</td>" if code + o in re24 else "<td>-</td>" for o in "012")
        + "</tr>"
        for name, code in GD_RUNNERS.items()
    )
    panels.append(table(["得点期待値", "0アウト", "1アウト", "2アウト"], matrix, "re-matrix"))
    _html_md(f"<div class='gs-wrap'><div class='gs-panels'>{''.join(panels)}</div></div>")
    st.caption(
        "得点期待値＝その状況からその回が終わるまでにトヨタが取った平均得点"
        f"（登録済みのトヨタの攻撃 {int(tables['re24']['count'].sum()):,}打席から計算）。"
        "盗塁・暴投など打席の途中の変化は、打者のRE24に含めません。"
    )


def render_home_game_section(tables, login_player=None):
    """ホーム: 試合データのチーム平均一覧とチームの課題"""
    st.subheader("Game Average")
    if not tables or tables["games"].empty or tables["pitch"].empty:
        st.info("この年の試合データがまだ登録されていません。")
        return
    labels = [ALL_GAMES] + GAME_TYPES
    n_games = len(tables["games"])
    st.caption(
        f"試合データのチーム平均（登録 {n_games}試合）。率はチーム全員の打席・投球を合計して計算しています。"
    )
    stats = [calc_team_stats(filter_game_tables(tables, g)) for g in labels]
    _html_md(
        _game_stats_table_html(labels, stats, GD_TEAM_GROUPS, GD_TEAM_PANELS)
    )
    render_re24_section(tables, login_player)
    if tables["opp"].empty:
        return
    st.subheader("チームの課題")
    st.caption(
        "対戦相手と比べて劣っている項目と、チーム全体より成績が落ちる状況を、差が大きい順に最大6つ表示します。"
        + ("登録試合数が少ないため、今は参考値です。" if n_games < 10 else "")
    )
    issues = find_team_issues(tables)
    if not issues:
        st.info("対戦相手と比べて大きく劣っている項目はありません。")
        return
    _html_md("<div class='is-grid'>" + "".join(
        f"<div class='is-card'><div class='is-title'>{_esc(x['title'])}</div>"
        f"<div class='is-note'>{_esc(x['name'])}</div>"
        f"<div class='is-row'><b>{x['value']}</b><span>{x['base']}</span><i>{x['gap']}</i></div>"
        f"<div class='is-note'>{_esc(x['note'])}</div></div>"
        for x in issues
    ) + "</div>")


GD_CHART_BG = "#0f172a"
# (表示名, 色, 印, 大きさ)
GD_PITCH_STYLES = [
    ("ボール", "#94a3b8", "circle-open", 9),
    ("見逃し", "#e2e8f0", "square", 9),
    ("ファウル", "#199e70", "diamond", 11),
    ("空振り", "#3987e5", "x", 10),
    ("打球", "#d95926", "circle", 12),
]


def _gd_chart_layout(fig, xr, yr, legend=True):
    fig.update_layout(
        height=470, margin=dict(l=6, r=6, t=6, b=64, autoexpand=False), dragmode=False,
        paper_bgcolor=GD_CHART_BG, plot_bgcolor=GD_CHART_BG,
        font=dict(color="#e2e8f0", size=12), showlegend=legend,
        legend=dict(orientation="h", x=0.5, xanchor="center", y=0, yanchor="top",
                    font=dict(color="#e2e8f0", size=12), itemsizing="constant"),
        xaxis=dict(range=xr, visible=False, fixedrange=True, constrain="domain"),
        yaxis=dict(range=yr, visible=False, fixedrange=True, scaleanchor="x",
                   constrain="domain"),
    )
    return fig


def _gd_zone_frame(fig, hand):
    """ストライクゾーンの線と、内角・外角の表示（捕手目線）"""
    for i in range(1, 3):
        for a, b in (((GD_ZONE_X0 + i * GD_CELL, GD_ZONE_Y0), (GD_ZONE_X0 + i * GD_CELL, GD_ZONE_Y1)),
                     ((GD_ZONE_X0, GD_ZONE_Y0 + i * GD_CELL), (GD_ZONE_X1, GD_ZONE_Y0 + i * GD_CELL))):
            fig.add_shape(type="line", x0=a[0], y0=a[1], x1=b[0], y1=b[1],
                          line=dict(color="rgba(226,232,240,.3)", width=1), layer="below")
    fig.add_shape(type="rect", x0=GD_ZONE_X0, x1=GD_ZONE_X1, y0=GD_ZONE_Y0, y1=GD_ZONE_Y1,
                  line=dict(color="#e2e8f0", width=2.5))
    left, right = ("外角", "内角") if hand == "左" else ("内角", "外角")
    for x, t in ((GD_ZONE_X0 + GD_CELL / 2, left), (GD_ZONE_X1 - GD_CELL / 2, right)):
        fig.add_annotation(x=x, y=322, text=t, showarrow=False, font=dict(size=13, color="#cbd5e1"))


def _gd_hover(t):
    return [
        f"{r['日付']} vs {_esc(r[GD_OPP])}<br>{_esc(_nfkc(r['投手名']))}（{r['_phand']}）<br>"
        f"{r['_ptype'] or '球種なし'} {r['_speed'] or '-'}km/h<br>"
        f"カウント {r['_b']}-{r['_s']}（B-S）{r['_o']}アウト<br>"
        f"{r['_kind']}{' ／ ' + _esc(_nfkc(r['打席結果'])) if r['_pa'] else ''}"
        for r in t.to_dict("records")
    ]


def _gd_pitch_fig(t, hand):
    fig = go.Figure()
    _gd_zone_frame(fig, hand)
    small = 0.7 if len(t) > 400 else 1.0
    for kind, color, symbol, size in GD_PITCH_STYLES:
        g = t[t["_kind"] == kind]
        fig.add_trace(go.Scatter(
            x=g["_px"], y=g["_py"], mode="markers", name=f"{kind} {len(g)}",
            marker=dict(color=color, symbol=symbol, size=size * small,
                        line=dict(color=color if "open" in symbol else GD_CHART_BG, width=1.2)),
            text=_gd_hover(g), hoverinfo="text",
        ))
    return _gd_chart_layout(fig, [-12, 313], [-15, 335])


def _gd_avg_color(v):
    """打率の色: .250を白として、高いほど赤・低いほど青"""
    rgb = (
        _lerp_rgb((255, 255, 255), (220, 38, 38), (v - 0.25) / 0.2)
        if v >= 0.25
        else _lerp_rgb((255, 255, 255), (29, 78, 216), (0.25 - v) / 0.25)
    )
    dark = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] < 145
    return f"rgb{rgb}", "#fff" if dark else "#111827"


def _gd_course_avg_fig(t, hand):
    """5×5のコース別打率（太枠の中がストライクゾーン）"""
    ab = t[~t["_pa"].isin(GD_NOT_AB) & (t["_row"] >= 0)]
    fig = go.Figure()
    xs, ys, tips = [], [], []
    for r in range(5):
        for c in range(5):
            g = ab[(ab["_row"] == r) & (ab["_col"] == c)]
            pos = 4 - c if hand == "左" else c
            x0 = GD_ZONE_X0 + (pos - 1) * GD_CELL
            y0 = GD_ZONE_Y0 + (3 - r) * GD_CELL
            n, h = len(g), int(g["_pa"].isin(GD_HITS).sum())
            bg, fg = _gd_avg_color(h / n) if n else ("rgba(255,255,255,.05)", "#64748b")
            fig.add_shape(type="rect", x0=x0 + 1.5, x1=x0 + GD_CELL - 1.5, y0=y0 + 1.5,
                          y1=y0 + GD_CELL - 1.5, fillcolor=bg, line_width=0, layer="below")
            txt = f"<b>{fmt_game_stat('打率', h / n)}</b><br>{n}-{h}" if n else "–"
            fig.add_annotation(x=x0 + GD_CELL / 2, y=y0 + GD_CELL / 2, text=txt,
                               showarrow=False, font=dict(size=13, color=fg))
            if n:
                xs.append(x0 + GD_CELL / 2)
                ys.append(y0 + GD_CELL / 2)
                tips.append(
                    f"{n}打数{h}安打<br>" + "・".join(_esc(_nfkc(v)) for v in g["打席結果"][:12])
                    + ("…" if n > 12 else "")
                )
    _gd_zone_frame(fig, hand)
    fig.add_trace(go.Scatter(x=xs, y=ys, text=tips, hoverinfo="text", mode="markers",
                             marker=dict(size=38, color="rgba(0,0,0,0)")))
    return _gd_chart_layout(fig, [-12, 313], [-15, 335], legend=False)


def _gd_spray_fig(t):
    """打球方向。座標は本塁が原点、横軸が一塁線、縦軸が三塁線なので45度回して描く"""
    fig = go.Figure()

    def arc(radius, a0, a1, n=40):
        ang = np.radians(np.linspace(a0, a1, n))
        return radius * np.sin(ang), radius * np.cos(ang)

    def area(x, y, color):
        fig.add_trace(go.Scatter(x=x, y=y, fill="toself", fillcolor=color, mode="lines",
                                 line=dict(color="rgba(226,232,240,.45)", width=1.2),
                                 hoverinfo="skip", showlegend=False))

    def fence(deg):
        return 290 + 35 * np.cos(np.radians(2 * deg))

    deg = np.linspace(-45, 45, 60)
    rad = np.radians(deg)
    fx, fy = fence(deg) * np.sin(rad), fence(deg) * np.cos(rad)
    area([0, *fx, 0], [0, *fy, 0], "#17352b")
    ix, iy = arc(140, -45, 45)
    area([0, *ix, 0], [0, *iy, 0], "#3b2f2a")
    b = 95 / np.sqrt(2)
    area([0, b, 0, -b, 0], [0, b, 2 * b, b, 0], "#17352b")
    for a in (-27, -9, 9, 27):
        r = np.radians(a)
        fig.add_shape(type="line", x0=140 * np.sin(r), y0=140 * np.cos(r),
                      x1=fence(a) * np.sin(r), y1=fence(a) * np.cos(r),
                      line=dict(color="rgba(226,232,240,.22)", width=1, dash="dot"))
    total = int(t["_dir"].isin(["L", "CL", "C", "CR", "R"]).sum())
    for a, key, name in ((-36, "L", "左"), (-18, "CL", "左中"), (0, "C", "中"),
                         (18, "CR", "右中"), (36, "R", "右")):
        n = int((t["_dir"] == key).sum())
        r = np.radians(a)
        pct = f"{n / total * 100:.0f}%" if total else "-"
        fig.add_annotation(x=(fence(a) + 34) * np.sin(r), y=(fence(a) + 34) * np.cos(r),
                           text=f"{name}<br><b>{pct}</b>", showarrow=False,
                           font=dict(size=13, color="#e2e8f0"))
    hit = t["_pa"].isin(GD_HITS)
    shape = {"ゴロ": "circle", "フライ": "triangle-up", "ライナー": "diamond"}
    for name, g, color in (("安打", t[hit], "#d95926"), ("安打以外", t[~hit], "#3987e5")):
        fig.add_trace(go.Scatter(
            x=(g["_hx"] - g["_hy"]) / np.sqrt(2), y=(g["_hx"] + g["_hy"]) / np.sqrt(2),
            mode="markers", name=f"{name} {len(g)}",
            marker=dict(color=color, size=8 if len(t) > 250 else 11,
                        symbol=[shape.get(_nfkc(v), "circle") for v in g["打球性質"]],
                        line=dict(color="#e2e8f0", width=1)),
            text=[f"{h}<br>{_esc(_nfkc(k))}" for h, k in zip(_gd_hover(g), g["打球性質"])],
            hoverinfo="text",
        ))
    for name, symbol in shape.items():
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=name,
                                 marker=dict(color="#94a3b8", symbol=symbol, size=10)))
    return _gd_chart_layout(fig, [-262, 262], [-25, 390])


def _render_game_charts(p, player):
    """試合成績の図（p は表示中の条件に合う、この選手への投球）"""
    hands = p["_bhand"][p["_bhand"].isin(["左", "右"])]
    hand = hands.mode().iloc[0] if not hands.empty else PLAYER_HANDS.get(player, "右")
    pitches = p[p["_is_pitch"] & p["_px"].notna() & p["_py"].notna()]
    balls = p[
        ~p["_pa"].isin(["", "K", "BB", "IBB", "HBP", "CI"]) & p["_hx"].notna() & p["_hy"].notna()
    ]
    ab = p[~p["_pa"].isin(GD_NOT_AB)]
    specs = [
        ("投球プロット", f"捕手目線・{hand}打 ／ n={len(pitches)}",
         _gd_pitch_fig(pitches, hand), "gs_fig_pitch"),
        ("コース別打率", f"捕手目線・太枠がストライクゾーン（打数-安打） ／ n={len(ab)}",
         _gd_course_avg_fig(p, hand), "gs_fig_course"),
        ("打球方向", f"打席が終わった打球のみ ／ n={len(balls)}", _gd_spray_fig(balls), "gs_fig_spray"),
    ]
    for ui, (title, note, fig, key) in zip(st.columns(3), specs):
        with ui:
            _html_md(
                f"<div class='eq-head'><div class='gs-group' style='margin-bottom:0'>{title}</div>"
                f"<div style='font-size:.78rem;opacity:.75;margin-bottom:6px'>{note}</div></div>"
            )
            st.plotly_chart(fig, use_container_width=True, key=key, theme=None,
                            config=NO_BAR)


def _gs_reset_filters():
    for k in "sborhtcvi":
        st.session_state[f"gs_{k}"] = []


def render_game_stats_tab(tables, player):
    if not tables or tables["games"].empty:
        st.info("この年の試合データがまだ登録されていません。管理者の「データ登録」から登録できます。")
        return
    mine = tables["appear"][tables["appear"]["player"] == player]
    if mine.empty:
        st.warning(f"{player} の試合成績データがありません。")
        return
    c1, c2 = st.columns([1, 2])
    game_type = c1.selectbox("試合種別", [ALL_GAMES] + GAME_TYPES, key="gs_type")
    games = tables["games"]
    games = games[games[GD_ID].isin(mine[GD_ID])]
    if game_type != ALL_GAMES:
        games = games[games["試合種別"] == game_type]
    names = {
        r["試合ID"]: f"{r['日付']} vs {r['対戦相手']}（{r['試合種別']}）"
        + ("" if r["試合ID"].count("_") < 2 else f" 第{r['試合ID'].rsplit('_', 1)[1]}試合")
        for r in games.sort_values(GD_ID, ascending=False).to_dict("records")
    }
    game_id = c2.selectbox(
        "試合", [""] + list(names),
        format_func=lambda g: names.get(g, "すべての試合"), key="gs_game",
    )
    if games.empty:
        st.info(f"{game_type}の出場データがありません。")
        return
    pitch = tables["pitch"]
    ptypes = [t for t in pitch["_ptype"].value_counts().index if t]
    with st.expander("🔍 詳細状況の選択（何も選ばない項目は「すべて」になります）", expanded=True):
        a, b, c = st.columns(3)
        s_sel = a.multiselect("ストライクカウント", [0, 1, 2], key="gs_s", placeholder="すべて")
        b_sel = b.multiselect("ボールカウント", [0, 1, 2, 3], key="gs_b", placeholder="すべて")
        o_sel = c.multiselect("アウトカウント", [0, 1, 2], key="gs_o", placeholder="すべて")
        r_sel = a.multiselect(
            "走者状況", list(GD_RUNNERS) + ["走者あり", "得点圏"], key="gs_r",
            placeholder="すべて",
        )
        h_sel = b.multiselect("対戦投手の左右", ["右", "左"], key="gs_h", placeholder="すべて")
        t_sel = c.multiselect("球種", ptypes, key="gs_t", placeholder="すべて")
        c_sel = a.multiselect("投球コース", GD_COURSE_OPTIONS, key="gs_c", placeholder="すべて")
        v_sel = b.multiselect(
            "球速帯", [x[0] for x in GD_SPEED_BANDS], key="gs_v", placeholder="すべて"
        )
        i_sel = c.multiselect(
            "イニング", ["序盤（1〜3回）", "中盤（4〜6回）", "終盤（7回以降）"], key="gs_i",
            placeholder="すべて",
        )
        st.button("条件をすべて解除", key="gs_reset", on_click=_gs_reset_filters)

    def cond(t):
        m = pd.Series(True, index=t.index)
        for sel, col in ((s_sel, "_s"), (b_sel, "_b"), (o_sel, "_o"), (h_sel, "_phand"),
                         (t_sel, "_ptype")):
            if sel:
                m &= t[col].isin(sel)
        if r_sel:
            hit = t["_runner"].isin([GD_RUNNERS[r] for r in r_sel if r in GD_RUNNERS])
            if "走者あり" in r_sel:
                hit |= t["_runner"] != "000"
            if "得点圏" in r_sel:
                hit |= t["_risp"] == 1
            m &= hit
        if c_sel:
            m &= _gd_course_mask(t, c_sel)
        if v_sel:
            hit = pd.Series(False, index=t.index)
            for label, lo, hi in GD_SPEED_BANDS:
                if label in v_sel:
                    hit |= (t["_speed"] >= lo) & (t["_speed"] < hi)
            m &= hit
        if i_sel:
            part = np.select([t["_inn"] <= 3, t["_inn"] <= 6], ["序", "中"], "終")
            m &= pd.Series(part, index=t.index).isin([x[0] for x in i_sel])
        return t[m]

    filtered = any([s_sel, b_sel, o_sel, r_sel, h_sel, t_sel, c_sel, v_sel, i_sel])
    cur = filter_game_tables(tables, game_type, game_id or None)
    stats = calc_game_stats(cur, player, cond if filtered else None)
    st.caption(
        f"**{player}** ／ 図: {game_type}・表: {ALL_GAMES}／{'／'.join(GAME_TYPES)} ／ {names.get(game_id, 'すべての試合')} ／ "
        f"{'詳細条件あり' if filtered else '全状況'} ／ 打席 n={stats['打席']}・投球 n={stats['_投球数']}"
    )
    shown = cur["pitch"][cur["pitch"]["player"] == player]
    shown = cond(shown) if filtered and not shown.empty else shown
    if shown.empty:
        st.info("条件に合う投球がないため、図は表示できません。")
    else:
        _render_game_charts(shown, player)
    labels, only = [ALL_GAMES] + GAME_TYPES, cond if filtered else None
    by_type = [
        calc_game_stats(filter_game_tables(tables, g, game_id or None), player, only) for g in labels
    ]
    _html_md(_game_stats_table_html(labels, by_type))
    if player in CATCHERS:
        render_catcher_section(tables, player, game_id or None)
    if filtered:
        st.caption(
            "打席の成績は「打席が終わった1球」が条件に合うものだけを数えます。"
            "出場試合数と守備は詳細状況では絞り込まれません。"
        )
    with st.expander("📑 対象の打席を表で見る"):
        t = cur["pitch"]
        t = t[(t["player"] == player) & (t["_pa"] != "")]
        t = cond(t) if filtered else t
        show = [GD_TYPE, "日付", GD_OPP, "イニング", "投手名", "投手投げ手左右", "アウトカウント",
                "ボールカウント", "ストライクカウント", "走者状況", "球種", "球速", "打席結果", "打点数"]
        st.dataframe(t[show], hide_index=True, use_container_width=True)
    with st.expander("ℹ️ 計算方法"):
        st.markdown(
            f"""
- **K%・BB%** ＝ 三振・四球 ÷ 打席　／　**得点圏打率** ＝ 走者が二塁か三塁にいる打数での打率
- **出塁率** ＝（安打＋四球＋死球）÷（打数＋四球＋死球＋犠飛）
- **wOBA** ＝（四球×{WOBA_W['BB']}＋死球×{WOBA_W['HBP']}＋単打×{WOBA_W['1B']}＋二塁打×{WOBA_W['2B']}＋三塁打×{WOBA_W['3B']}＋本塁打×{WOBA_W['HR']}）÷（打数＋四球＋犠飛＋死球）。敬遠は除きます
- **RE24** ＝ 打席ごとの（打席後の得点期待値 − 打席前の得点期待値 ＋ 入った得点）の合計。得点期待値は、トヨタの全攻撃から出した「走者状況×アウト」24通りの、その回の終わりまでの平均得点です
- **見逃し%・空振り%・ファール%・スイング%** ＝ それぞれの球数 ÷ 全投球（スイング ＝ 空振り＋ファール＋打球。バントも含みます）
- **SZ-／BZ-スイング%** ＝ ストライクゾーン／ボールゾーンの投球のうちスイングした割合
- **コンタクト%** ＝（ファール＋打球）÷ スイング。SZ-／BZ- はそれぞれのゾーン内で計算
- **守備機会** ＝ 刺殺＋補殺＋失策（「捕球順」から計算）　／　**守備率** ＝（刺殺＋補殺）÷ 守備機会
"""
        )


def _clear_game_caches():
    st.cache_data.clear()
    load_game_tables.clear()


def render_game_register():
    st.info("試合データ（Excel または CSV）を選ぶと、全選手分をまとめて登録します。複数の試合も一度に選べます。")
    files = st.file_uploader(
        "試合データをアップロード", type=["xlsx", "xlsm", "csv"],
        accept_multiple_files=True,
        key=f"gd_files_{st.session_state.get('gd_round', 0)}",
    )
    _show_done("gd_done")
    entries, ready = [], True
    for n, file in enumerate(files or []):
        with st.container(border=True):
            st.markdown(f"**{_esc(file.name)}**")
            try:
                df = read_game_file(file)
                day, opp = game_file_summary(df)
            except Exception as e:
                st.error(f"読み込めませんでした: {e}")
                ready = False
                continue
            if day[:4] not in YEARS:
                st.error(f"{day[:4]}年の試合は登録できません（対象: {'・'.join(YEARS)}年）。")
                ready = False
                continue
            c1, c2, c3 = st.columns(3)
            c1.text_input("日付", day, disabled=True, key=f"gd_day_{file.file_id}")
            opp = c2.text_input("対戦相手", opp, key=f"gd_opp_{file.file_id}").strip()
            game_type = c3.selectbox(
                "試合種別", GAME_TYPES, index=None, placeholder="OP戦か公式戦を選択",
                key=f"gd_type_{file.file_id}",
            )
            try:
                saved = load_game_tables(day[:4])[0]["games"]
            except Exception as e:
                st.error(f"登録済みデータを確認できませんでした: {e}")
                ready = False
                continue
            opp_key = opp.replace("_", " ")
            base_id = f"{day}_{opp_key}"
            same = (
                []
                if saved.empty
                else [g for g in saved[GD_ID] if g == base_id or g.startswith(base_id + "_")]
            )
            game_id = base_id
            if same:
                how = st.radio(
                    "同じ日・同じ相手の試合がすでに登録されています",
                    ["上書きする", "ダブルヘッダーの別の試合として追加する"],
                    key=f"gd_dup_{file.file_id}",
                )
                game_id = same[-1] if how == "上書きする" else f"{base_id}_{len(same) + 1}"
                if how == "上書きする" and len(same) > 1:
                    game_id = st.selectbox("上書きする試合", same, key=f"gd_ow_{file.file_id}")
            df[GD_ID], df[GD_OPP], df[GD_TYPE] = game_id, opp, game_type or ""
            t = build_game_tables(df)
            unknown = sorted({
                _nfkc(r) for r in t["pitch"].loc[t["pitch"]["_pa"] == "?", "打席結果"]
            })
            if unknown:
                st.warning(
                    "判定できない打席結果があります（アウトの打数として数えます）: " + "、".join(unknown)
                )
            stranger = sorted(set(t["pitch"]["player"]) - set(PLAYERS))
            if stranger:
                st.warning("選手一覧にない打者がいます: " + "、".join(stranger))
            with st.expander("登録前に成績を確認"):
                keys = ["打席", "打数", "安打", "二塁打", "三塁打", "本塁打", "打点", "四球", "死球",
                        "三振", "犠打", "犠飛", "盗塁", "守備機会", "失策数"]
                names = sort_players_by_number(t["appear"]["player"].unique().tolist())
                check = pd.DataFrame([
                    {"選手": p, **{k: v for k, v in calc_game_stats(t, p).items() if k in keys}}
                    for p in names
                ])
                st.dataframe(check[["選手"] + keys], hide_index=True, use_container_width=True)
            if not game_type or not opp:
                ready = False
            entries.append((day[:4], game_id, df))
    ids = [g for _, g, _ in entries]
    if len(ids) != len(set(ids)):
        st.error("同じ日・同じ相手のファイルが重なっています。ダブルヘッダーは1試合ずつ登録してください。")
        ready = False
    if files:
        if not ready:
            st.caption("すべてのファイルで試合種別を選び、エラーがなくなると保存できます。")
        if st.button("試合データを保存", type="primary", disabled=not ready, key="gd_save"):
            try:
                with st.spinner("GitHubに保存中..."):
                    for year in sorted({y for y, _, _ in entries}):
                        new = [d for y, _, d in entries if y == year]
                        new_ids = [g for y, g, _ in entries if y == year]
                        old = fetch_game_detail(year)
                        if not old.empty:
                            old = old[~old[GD_ID].isin(new_ids)]
                        merged = pd.concat([old] + new, ignore_index=True).fillna("")
                        ok, msg = save_to_github(merged, game_detail_path(year))
                        if not ok:
                            raise RuntimeError(msg)
            except Exception as e:
                _clear_game_caches()
                st.error(f"保存に失敗しました: {e}")
            else:
                _clear_game_caches()
                st.session_state["gd_done"] = f"✅ {len(entries)}試合を保存しました。"
                _next_round("gd_round")
                st.rerun()
    with st.expander("🗂️ 登録済みの試合を確認・削除"):
        year = st.radio("年", YEARS, horizontal=True, key="gd_list_year")
        try:
            games = load_game_tables(year)[0]["games"]
        except Exception as e:
            st.error(f"読み込めませんでした: {e}")
            return
        if games.empty:
            st.info(f"{year}年の試合データはまだ登録されていません。")
            return
        st.dataframe(games.drop(columns=[GD_ID]), hide_index=True, use_container_width=True)
        target = st.selectbox(
            "削除する試合", games[GD_ID].tolist(), index=None,
            placeholder="試合を選択", key="gd_del_target",
        )
        if target and st.button(f"「{target}」を完全に削除する", key="gd_del_btn"):
            try:
                old = fetch_game_detail(year)
                ok, msg = save_to_github(old[old[GD_ID] != target], game_detail_path(year))
                if not ok:
                    raise RuntimeError(msg)
                _clear_game_caches()
                st.rerun()
            except Exception as e:
                st.error(f"削除に失敗しました: {e}")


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
# (列名のキー, 0点の値, 10点の値)。アッパースイング度は基準範囲に入った割合で採点
OV_HEX_SPECS = [
    ("バットスピード", 95.0, 125.0),
    ("スイング時間", 0.20, 0.12),
    ("アッパースイング度", 0.20, 0.80),
    ("打球速度", 120.0, 160.0),
    ("ミート力", 35.0, 90.0),
    ("パワー", 2.5, 5.0),
]
HEX_LABELS = ["バットスピード", "スイング時間", "アッパースイング角度", "打球速度", "ミート力", "パワー"]
OV_DIGITS3 = ["時間", "手の最大スピード", "xwOBA", "xBA"]
OV_NO_BEST = ["角度", "方向", "アッパー"]
# タイルに色を付ける指標
OV_COLOR_RULES = [
    "ミート力", BLASTS_COL, "xwOBA", "xBA", "バット角度", "バットの角度", "打球方向", "飛距離", "打球角度",
    "打球速度", "手の最大スピード", "パワー", "体の回転によるバットの加速の大きさ", "バットスピード", "スイング時間",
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
.st-key-hex_elite,.st-key-hex_normal{height:580px !important;min-height:580px;flex:none !important;box-sizing:border-box;
  border-radius:14px;padding:10px;display:flex;flex-direction:column;justify-content:space-between}
.st-key-hex_normal{border:1px solid rgba(255,255,255,.16);
  background:linear-gradient(160deg,#1e293b,#0f172a);box-shadow:0 4px 14px rgba(0,0,0,.3)}
.st-key-hex_elite{border:3px solid #ef4444 !important;
  background:radial-gradient(circle at 50% 55%,rgba(239,68,68,.30),rgba(127,29,29,.10)),#0f172a;
  box-shadow:0 0 24px rgba(239,68,68,.45)}
.ov-hex-blue{background:#eff6ff;color:#1e3a8a;border:2px solid #3b82f6}
.ov-hex-white{background:#ffffff;color:#111827;border:2px solid #cbd5e1}
.ov-dev-card{height:580px;box-sizing:border-box;border-radius:14px;padding:12px 14px;
  background:linear-gradient(160deg,#1e293b,#0f172a);display:flex;flex-direction:column;
  border:1px solid rgba(96,165,250,.4);box-shadow:0 4px 14px rgba(0,0,0,.3);color:#fff}
.ov-dev-title{font-size:1.15rem;font-weight:800;padding-bottom:6px;margin-bottom:8px;
  border-bottom:2px solid #3b82f6;color:#f8fafc}
.ov-dev-body{flex:1 1 auto;min-height:0;overflow-y:auto}
.ov-dev-table{width:100%;height:100%;border-collapse:collapse;line-height:1.25;margin:0 !important}
.ov-dev-table.s{font-size:1.02rem}.ov-dev-table.m{font-size:1.14rem}.ov-dev-table.l{font-size:1.28rem}.ov-dev-table.xl{font-size:1.55rem}
.ov-dev-table th{background:#1e3a6b;color:#e2e8f0;padding:4px 10px !important;height:30px;font-size:.9rem;
  border:1px solid rgba(255,255,255,.16) !important;text-align:left;font-weight:800;position:sticky;top:0}
.ov-dev-table td{padding:3px 10px !important;border:1px solid rgba(255,255,255,.14) !important;
  vertical-align:middle;font-weight:700;color:#fff}
.ov-dev-table th:last-child,.ov-dev-table td:last-child:not(:first-child){text-align:right;white-space:nowrap}
.ov-dev-table tr.cat td{height:26px;font-size:.88rem;font-weight:800;color:#fde68a;
  background:rgba(251,191,36,.14)}
.ov-dev-title span{float:right;font-size:.8rem;font-weight:700;line-height:1.75rem;color:#cbd5e1}
.ov-dev-title b{color:#ff5c5c}.ov-dev-title i{color:#5aa9ff;font-style:normal}
.ov-dev-table td.ov-dev-ok,.ov-dev-table td.ov-dev-ng{font-size:1.12em;font-weight:900}
.ov-dev-table td.ov-dev-ok{color:#ff5c5c}.ov-dev-table td.ov-dev-ng{color:#5aa9ff}
.ov-dev-table td.ov-dev-cur-na{color:#94a3b8;font-size:.84em;font-weight:500}
.ov-detail-box{border-radius:12px;padding:10px 14px;margin:4px 0 14px;
  background:rgba(36,59,85,.35);border:1px solid rgba(255,255,255,.16)}
.cb-hero-card{border-radius:16px;padding:14px;background:linear-gradient(135deg,#1e293b,#0f172a);
  border:1px solid rgba(255,255,255,.16);box-shadow:0 6px 18px rgba(0,0,0,.28);height:100%}
.cb-hero-photo{border-radius:12px;height:320px !important;width:100% !important;object-fit:cover !important;object-position:top;display:block}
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
</style>
"""


def _ov_fmt(name):
    return 3 if any(k in name for k in OV_DIGITS3) else 1


def _is_ov_metric(name):
    """画面に出す指標の列か（投球速度と、スコア系の一部は出さない）"""
    s = str(name)
    return any(k in s for k in OV_KEYWORDS) and not any(k in s for k in ["投球速度"] + OV_EXCLUDED_METRICS)


@st.cache_data(show_spinner=False)
def prepare_overview_data(df, _model):
    if df is None or df.empty:
        return pd.DataFrame(), []
    d, out = _tidy_base(df, _model)
    metrics = [c for c in d.columns if _is_ov_metric(c)]
    cols = {c: _extract_metric_series(d, c).replace([np.inf, -np.inf], np.nan) for c in metrics}
    cols = {c: v for c, v in cols.items() if v.notna().any()}
    return out.assign(**cols), list(cols)


def _rank_of(means, player, smaller=False):
    """選手ごとの平均から (順位, 人数, 上位%)。データがなければ None"""
    s = means.dropna()
    if player not in s.index:
        return None
    rank = int((s < s[player]).sum() if smaller else (s > s[player]).sum()) + 1
    return rank, len(s), rank / len(s) * 100.0


def _rank_label(rank):
    return f"{rank[0]}/{rank[1]}・上位{rank[2]:.0f}%"


# --- 6項目能力図 ---
def _hex_means(df, player_col, zone_y):
    """能力図の6項目について、選手ごとの平均の一覧"""
    out = []
    for key, _, _ in OV_HEX_SPECS:
        col = _resolve_col(df.columns, key)
        if col is None:
            out.append(pd.Series(dtype=float))
            continue
        vals = _to_num(df[col])
        if key == UPPER_KEY:
            vals = upper_hit_series(vals, zone_y)
        out.append(vals.groupby(df[player_col]).mean())
    return out


def _hex_scores(values):
    """6項目の値を0〜10点にする"""
    return [
        0.0 if pd.isna(v) else round(float(np.clip((v - lo) / (hi - lo) * 10.0, 0.0, 10.0)), 1)
        for v, (_, lo, hi) in zip(values, OV_HEX_SPECS)
    ]


def _hex_trace(scores, color, fill, width, size, **kwargs):
    return go.Scatterpolar(
        r=scores + scores[:1], theta=HEX_LABELS + HEX_LABELS[:1], mode="lines+markers",
        line=dict(color=color, width=width), marker=dict(size=size, color=color),
        fill="toself", fillcolor=fill, **kwargs,
    )


def _build_mini_hex_fig(scores, line_color, fill_color):
    fig = go.Figure(_hex_trace(scores, line_color, fill_color, 3.5, 6, showlegend=False))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 10], tickvals=[0, 5, 10],
                            tickfont=dict(size=8, color="#cbd5e1")),
            angularaxis=dict(tickfont=dict(size=10, color="#fff")),
            bgcolor="rgba(15, 23, 42, 0.55)",
        ),
        paper_bgcolor="#0f172a", height=230, margin=dict(l=70, r=70, t=26, b=26),
    )
    return fig


def _dev_goal_met(goal, current):
    """育成シートの目標を達成しているか（どちらも表示どおりの数値で比べる）"""
    num = r"\d+(?:\.\d+)?|\.\d+"
    cur = re.search(rf"-?(?:{num})", current)
    if not cur:
        return False
    value = float(cur.group())
    text = _nfkc(goal)
    span = re.search(rf"({num})\s*[~〜-]\s*({num})", text)
    if span:
        return float(span.group(1)) <= value <= float(span.group(2))
    nums = re.findall(num, text)
    if not nums:
        return False
    target = float(nums[-1])
    if "以下" in text or "以内" in text or text.startswith("失策"):
        return value <= target
    return value >= target

def _calc_dev_sheet_current(key, player, practice_df, game_df, tables=None):
    """育成シートの目標に対する現状を (文字, 数値があるか) で返す"""
    if key and key.startswith("game:"):
        return calc_dev_stat(tables, player, key[5:])
    df, col_key, agg, unit = {
        "practice_upper_avg": (practice_df, "アッパースイング度", "mean", "°"),
        "practice_ev_max": (practice_df, "打球速度", "max", "km/h"),
        "game_bat_speed_avg": (game_df, "バットスピード", "mean", "km/h"),
        "game_01s_bat_speed_avg": (game_df, "バットスピード", "mean", "km/h"),
    }.get(key, (None, "", "", ""))
    if df is not None and not df.empty:
        if key.startswith("game_"):
            df = df[df[_player_col(df)].map(lambda x: _is_login_player(x, player))]
        if key == "game_01s_bat_speed_avg":  # 3列目がストライクカウント
            df = df[pd.to_numeric(df.iloc[:, 2], errors="coerce") != 2]
        col = _resolve_col(df.columns, col_key)
        value = _to_num(df[col]).agg(agg) if col else np.nan
        if pd.notna(value):
            return f"{value:.1f}{unit}", True
    return "数値なし", False


def _render_dev_sheet_html(player, practice_df, game_df, tables=None):
    sheet = DEVELOPMENT_SHEETS.get(_resolve_player_option(player, list(DEVELOPMENT_SHEETS)))
    if not sheet:
        return (
            "<div class='ov-dev-card'><div class='ov-dev-title'>📋 育成シート</div>"
            "<div style='font-size:.85rem;color:#94a3b8;padding:12px 4px;'>この選手の育成シートは未登録です。</div>"
            "</div>"
        )
    body = ""
    for cat, items in sheet:
        body += f"<tr class='cat'><td colspan='2'>{_esc(cat)}</td></tr>"
        for goal, key in items:
            cur, has_val = _calc_dev_sheet_current(key, player, practice_df, game_df, tables)
            cls = "ov-dev-cur-na" if not has_val else "ov-dev-ok" if _dev_goal_met(goal, cur) else "ov-dev-ng"
            body += f"<tr><td>{_esc(goal)}</td><td class='{cls}'>{_esc(cur)}</td></tr>"
    # 目標の数に合わせて文字の大きさを変え、枠いっぱいに表示する
    n_goals = sum(len(items) for _, items in sheet)
    size = "s" if n_goals >= 8 else "m" if n_goals >= 5 else "l" if n_goals >= 3 else "xl"
    return (
        "<div class='ov-dev-card'>"
        "<div class='ov-dev-title'>📋 育成シート<span><b>赤</b>＝達成　<i>青</i>＝未達成</span></div>"
        f"<div class='ov-dev-body'><table class='ov-dev-table {size}'>"
        f"<thead><tr><th>目標</th><th>現状</th></tr></thead><tbody>{body}</tbody></table></div></div>"
    )


def _render_hex_radar(cur_all, player, practice_df, game_df, tables):
    """育成シート・試合成績カード・6項目能力図の3枚"""
    means = _hex_means(cur_all, "player", cur_all["_zoneY"])
    scores = {p: _hex_scores([m.get(p, np.nan) for m in means]) for p in cur_all["player"].unique()}
    totals = pd.Series({p: sum(v) for p, v in scores.items()})
    my_total = float(totals[player])
    if my_total >= totals.quantile(0.67):
        tier, color, fill = "ov-hex-red", "#dc2626", "rgba(220, 38, 38, 0.28)"
    elif my_total <= totals.quantile(0.33):
        tier, color, fill = "ov-hex-blue", "#2563eb", "rgba(37, 99, 235, 0.28)"
    else:
        tier, color, fill = "ov-hex-white", "#f8fafc", "rgba(248, 250, 252, 0.22)"
    is_elite = tier == "ov-hex-red"
    badge = "<span class='ov-elite'>🔥 TOP 33% 好成績</span>" if is_elite else ""
    col_dev, col_stats, col_radar = st.columns([1.15, 1.2, 1.3])
    with col_dev:
        _html_md(_render_dev_sheet_html(player, practice_df, game_df, tables))
    with col_stats:
        _html_md(_render_stats_card_html(player, tables, is_elite))
    with col_radar, st.container(key="hex_elite" if is_elite else "hex_normal"):
        _html_md(
            f"<div class='ov-hex-banner {tier}'>{badge}"
            f"🕸️ 6項目能力図（0〜10点評価） ／ 合計 <b>{my_total:.1f} / 60.0</b></div>"
        )
        fig = go.Figure([
            _hex_trace(_hex_scores([m.mean() for m in means]), "rgba(180, 190, 210, 0.6)",
                       "rgba(180, 190, 210, 0.08)", 1.5, 5, name="Team Average（薄線）", line_dash="dot"),
            _hex_trace(scores[player], color, fill, 5, 8, name=f"{player}（太線）"),
        ])
        fig.update_layout(
            polar=dict(
                radialaxis=dict(visible=True, range=[0, 10], tickvals=[0, 2, 4, 6, 8, 10]),
                angularaxis=dict(tickfont=dict(size=11, color="#fff")),
                bgcolor="rgba(15, 23, 42, 0.35)",
            ),
            paper_bgcolor="rgba(0,0,0,0)", height=490, margin=dict(l=88, r=88, t=24, b=20),
            legend=dict(font=dict(color="#fff"), orientation="h", yanchor="bottom", y=1.04,
                        xanchor="center", x=0.5),
        )
        st.plotly_chart(fig, use_container_width=True, config=NO_BAR)


def _render_spark(me_df, all_df, col, key, color="#4a90d9", height=155):
    """測定日ごとの推移グラフ（本人とTeam Average）"""
    mine = me_df.dropna(subset=[col]).groupby("DayStr")[col].mean()
    days = mine.index.tolist()
    team = all_df.groupby(["DayStr", "player"])[col].mean().groupby("DayStr").mean().reindex(days)
    fig = go.Figure([
        go.Scatter(x=days, y=team.values, name="Team Average", mode="lines+markers", connectgaps=True,
                   line=dict(color="#999", width=2, dash="dot"), marker=dict(size=4, color="#999")),
        go.Scatter(x=days, y=mine.values, name="本人", mode="lines+markers",
                   line=dict(color=color, width=3), marker=dict(size=6)),
    ])
    fig.update_layout(
        height=height, margin=dict(l=5, r=5, t=5, b=5), showlegend=False, hovermode="x unified",
        xaxis=dict(type="category", showgrid=False, tickmode="array", tickvals=days,
                   ticktext=[f"{d[5:7]}月" for d in days]),
        yaxis=dict(showgrid=True, gridcolor="rgba(150,150,150,.2)"),
    )
    st.plotly_chart(fig, use_container_width=True, config=NO_BAR, key=key)


def _render_key_metrics(me, cur_all, metrics, player, means, team):
    """主要3項目のカードと推移グラフ。表示した列名を返す"""
    used = set()
    for ui, (key, label, smaller, digits, unit) in zip(st.columns(3), OV_KEY_METRICS):
        col = _resolve_col(metrics, key)
        with ui:
            if col is None or me[col].dropna().empty:
                st.info(f"{label} のデータがありません")
                continue
            used.add(col)
            vals, avg = me[col].dropna(), me[col].mean()
            if smaller is None:
                hits = upper_hit_series(cur_all[col], cur_all["_zoneY"]).groupby(cur_all["player"]).mean() * 100
                rank, t_avg = _rank_of(hits, player), hits.mean()
                diff = hits[player] - t_avg
                good, arrow = diff >= 0, "▲" if diff >= 0 else "▼"
                sub1 = f"理想範囲への的中率 <b>{hits[player]:.1f}%</b>"
                team_txt, diff_txt = f"チーム {t_avg:.1f}%", f"{diff:+.1f}pt"
            else:
                rank, diff = _rank_of(means[col], player, smaller), avg - team[col]
                good, arrow = (diff < 0) if smaller else (diff > 0), "▲" if diff > 0 else "▼"
                sub1 = f"{'最速' if smaller else '最高'} <b>{_best(vals, smaller):.{digits}f} {unit}</b> ／ n={len(vals)}"
                team_txt, diff_txt = f"Team Average {team[col]:.{digits}f}", f"{diff:+.{digits}f}"
            rank_txt = f"<span class='ov-rank'>Rank {_rank_label(rank)}</span>" if rank else ""
            _html_md(
                f"<div class='hm-card hm-top'><div class='hm-title'>{_esc(label)}（Average）</div>"
                f"<div class='ov-big'>{avg:.{digits}f}<small>{unit}</small></div>"
                f"<div class='hm-sub'>{sub1}</div><div class='hm-sub'>{team_txt} {rank_txt} "
                f"<span class='{'ov-up' if good else 'ov-down'}'>{arrow} {diff_txt}</span></div></div>"
            )
            _render_spark(me, cur_all, col, f"ov_spark_{key}")
    return used


def _toggle_button(state_key, name, key, open_label, close_label):
    """押すたびに name の詳細を開閉するボタン"""
    is_open = st.session_state.get(state_key) == name
    if st.button(close_label if is_open else open_label, key=key, use_container_width=True):
        st.session_state[state_key] = None if is_open else name
        st.rerun()


def render_player_overview(db_df, model, player, db_game=None, tables=None):
    data, metrics = prepare_overview_data(db_df, model)
    if data.empty or not metrics:
        st.info("集計できる指標データがありません。")
        return
    _html_md(HOME_CSS + OV_CSS + GD_CSS)
    conds = sorted(data["cond"].unique())
    st.session_state.setdefault("ov_conds", conds)
    st.session_state["ov_conds"] = [c for c in st.session_state["ov_conds"] if c in conds]
    st.session_state.setdefault("ov_period", HOME_DEFAULT_PERIOD)
    pop_col, info_col = st.columns([1.4, 5.6])
    with pop_col, st.popover("🎛️ 期間・打撃条件"):
        period = st.selectbox("📅 期間", PERIODS, key="ov_period")
        sel_conds = st.multiselect("打撃条件", conds, key="ov_conds")
    if not sel_conds:
        st.warning("打撃条件を1つ以上選択してください。")
        return
    cur_all = latest_days(data[data["cond"].isin(sel_conds)], "player", PERIOD_DAYS[period], day_col="Day").copy()
    if BLASTS_COL in metrics:  # 選んだ範囲のミート力で、選手ごとに計算し直す
        cur_all[BLASTS_COL] = compute_blasts_series(cur_all, "player")
    me = cur_all[cur_all["player"] == player]
    if me.empty:
        st.warning(f"{player} の {period} のデータがありません。期間を広げてみてください。")
        return
    info_col.caption(
        f"**{player}** ／ 期間: **{period}**（{me['Day'].min():%Y-%m-%d}〜{me['Day'].max():%Y-%m-%d}） ／ "
        f"条件: {', '.join(sel_conds)} ／ n={len(me)}"
    )
    _render_hex_radar(cur_all, player, me, db_game, tables)
    if player in CATCHERS and tables:
        render_catcher_section(tables, player)
    means = cur_all.groupby("player")[metrics].mean()
    team = means.mean()
    st.subheader("⭐ 主要3項目")
    used = _render_key_metrics(me, cur_all, metrics, player, means, team)
    st.subheader("📋 その他の全項目")
    st.caption("項目ブロックを押すと下に推移グラフが開きます。もう一度押すと閉じます。")
    others, table = [m for m in metrics if m not in used], {}
    for name in metrics:
        vals = me[name].dropna()
        if vals.empty:
            continue
        f, u, smaller = f".{_ov_fmt(name)}f", _pct(name), _is_smaller_better(name)
        no_best = any(k in name for k in OV_NO_BEST)
        rank = _rank_of(means[name], player, smaller)
        table[name] = dict(
            avg=vals.mean(), n=len(vals), rank=rank, avg_txt=f"{vals.mean():{f}}{u}",
            team=f"{team[name]:{f}}{u}", best="-" if no_best else f"{_best(vals, smaller):{f}}{u}",
            ext=f"範囲 {vals.min():{f}}{u} 〜 {vals.max():{f}}{u}" if no_best
            else f"{'最速' if smaller else '最高'} {_best(vals, smaller):{f}}{u}",
        )
    for i in range(0, len(others), 4):
        row = others[i : i + 4]
        for ui, name in zip(st.columns(4), row):
            t = table.get(name)
            with ui:
                if t is None:
                    _html_md(
                        f"<div class='ov-tile'><div class='ov-tname'>{_esc(name)}</div>"
                        "<div class='ov-tsub'>データなし</div></div>"
                    )
                    continue
                style = ""
                if any(k in name for k in OV_COLOR_RULES):
                    style = "style='background:{};color:{}'".format(*get_color(t["avg"], name))
                _html_md(
                    f"<div class='ov-tile' {style}><div class='ov-tname'>{_esc(name)}</div>"
                    f"<div class='ov-tval'>{t['avg_txt']}</div><div class='ov-tsub'>{t['ext']}</div>"
                    f"<div class='ov-tsub'>Team Average {t['team']} （Rank {_rank_label(t['rank'])}） ／ n={t['n']}</div></div>"
                )
                _toggle_button("ov_open_metric", name, f"ov_toggle_{name}",
                               "▼ 推移グラフを表示", "▲ 推移グラフを閉じる")
        name = st.session_state.get("ov_open_metric")
        if name in row and name in table:
            _html_md(f"<div class='ov-detail-box'><b>📈 {_esc(name)} 推移グラフ（本人 vs Team Average）</b></div>")
            _render_spark(me, cur_all, name, f"ov_detail_chart_{name}", color="#f59e0b", height=250)
    with st.expander("📑 表で見る（全項目）"):
        st.dataframe(pd.DataFrame([
            {"指標": name, "Average": t["avg_txt"], "Best": t["best"], "Team Average": t["team"],
             "Rank": "{}/{}（上位{:.0f}%）".format(*t["rank"]), "n": t["n"]}
            for name, t in table.items()
        ]), hide_index=True, use_container_width=True)


# =========================================================
# 👤 個人分析 ＞ コース別分析・打球角度×速度マップ
# =========================================================
def _get_valid_metrics(df):
    names = [c for c in df.columns if _is_ov_metric(c) and pd.to_numeric(df[c], errors="coerce").notna().any()]
    first = ["xwOBA", "xBA", BLASTS_COL, "バットスピード (km/h)", "スイング時間 (秒)", "アッパースイング度 (°)"]
    return [m for m in first if m in names] + [m for m in names if m not in first]


def _extract_metric_series(df, metric):
    """指標の値。Blastsは渡した範囲のミート力で計算し、手の最大スピードは「バットスピード÷手の最大スピード」の比率にする"""
    if metric == BLASTS_COL:
        return compute_blasts_series(df)
    vals = _to_num(df[metric])
    if "手の最大スピード" in metric and "バットスピード (km/h)" in df.columns:
        return _to_num(df["バットスピード (km/h)"]) / vals
    return vals


def _team_rank(df, player_col, player, metric):
    """チームの (平均, 順位, 人数)。計算できなければ None"""
    if df.empty or metric not in df.columns:
        return None, None, None
    vals = compute_blasts_series(df, player_col) if metric == BLASTS_COL else _extract_metric_series(df, metric)
    means = vals.groupby(df[player_col]).mean().dropna()
    rank = _rank_of(means, player, _is_smaller_better(metric))
    return (float(means.mean()), rank[0], rank[1]) if rank else (None, None, None)


def _metric_summary(df, team_df, player_col, player, metric, fmt):
    """1つの指標の値・平均・最高・チーム平均・順位（表示用の文字つき）"""
    vals = _extract_metric_series(df, metric)
    team, rank, total = _team_rank(team_df, player_col, player, metric)
    is_time, u, has = _is_smaller_better(metric), _pct(metric), vals.notna().any()
    return dict(
        name=metric, vals=vals, n=int(vals.count()), rank=rank, total=total,
        avg=f"{vals.mean():{fmt}}{u}" if has else "-",
        best=f"{_best(vals, is_time):{fmt}}{u}" if has else "-",
        best_label="MIN" if is_time else "MAX",
        team="-" if team is None else f"{team:{fmt}}{u}",
        rank_txt="-" if rank is None else f"{rank}/{total}",
    )


def _practice_filter(ui, df, player, player_col, key):
    """期間・打撃条件の選択欄。(期間, 打撃条件, 表を絞り込む関数) を返す"""
    conds = sorted(_cond_series(df).unique())
    dates = pd.to_datetime(_day_str(df[df[player_col] == player]), errors="coerce").dropna().dt.date
    span = (dates.min(), dates.max()) if len(dates) else (datetime.date.today(),) * 2
    picked = None
    with ui, st.popover("🎛️ 期間・打撃条件"):
        period = st.selectbox("📅 期間", PERIODS + ["日付を指定"], index=1, key=f"period_range_{key}")
        if period == "日付を指定":
            picked = st.date_input("分析期間", value=span, key=f"range_{key}")
        sel = st.multiselect("打撃条件 (U列)", conds, default=conds, key=f"cond_{key}")

    def cut(t):
        t = t[_cond_series(t).isin(sel)]
        if picked and len(picked) == 2:
            day = pd.to_datetime(_day_str(t), errors="coerce").dt.date
            t = t[day.between(*picked)]
        return add_blasts_to_df(latest_days(t, player_col, PERIOD_DAYS.get(period)))

    return period, sel, cut


def _inside_negative_x(df, player_col):
    """練習データの左右（捕手から見た向き）を「マイナス＝内角」にそろえる。左打者は反転"""
    if df.empty or "StrikeZoneX" not in df.columns:
        return df
    x = pd.to_numeric(df["StrikeZoneX"], errors="coerce")
    return df.assign(StrikeZoneX=x.where(df[player_col].map(PLAYER_HANDS) != "左", -x))


def _build_impact_point_fig(df, metric, vals, hand):
    fig = go.Figure()
    bx = 75 if hand == "左" else -75
    gray = dict(fillcolor="rgba(200,200,200,0.4)", line_width=0)
    fig.add_shape(type="rect", x0=-250, x1=250, y0=-50, y1=300, fillcolor="#8B4513", line_width=0, layer="below")
    fig.add_shape(type="path", path="M -30 15 L 30 15 L 30 8 L 0 0 L -30 8 Z", fillcolor="white",
                  line=dict(color="#444", width=2))
    fig.add_shape(type="rect", x0=bx - 15, x1=bx + 15, y0=20, y1=160, **gray)
    fig.add_shape(type="circle", x0=bx - 10, x1=bx + 10, y0=165, y1=195, **gray)
    fig.add_shape(type="rect", x0=SZ_X_MIN, x1=SZ_X_MAX, y0=SZ_Y_MIN, y1=SZ_Y_MAX,
                  line=dict(color="rgba(255,255,255,0.8)", width=4))
    t = pd.DataFrame({"x": _to_num(df["StrikeZoneX"]), "y": _to_num(df["StrikeZoneY"]), "v": vals,
                      "day": df["DateTime"]}).dropna(subset=["x", "y", "v"])
    fig.add_trace(go.Scatter(
        x=t["x"], y=t["y"], mode="markers", hoverinfo="text", showlegend=False,
        text=[f"日時: {r.day}<br>X: {r.x:.1f} / Y: {r.y:.1f}<br>{metric}: {r.v:.3f}" for r in t.itertuples()],
        marker=dict(size=14, color=[get_color(r.v, metric, _zone_row(r.y))[0] for r in t.itertuples()],
                    line=dict(width=1.2, color="white")),
    ))
    fig.update_layout(
        height=720, margin=dict(l=0, r=0, t=10, b=0),
        xaxis=dict(range=[-130, 130], visible=False), yaxis=dict(range=[-20, 230], visible=False),
    )
    return fig


def _render_course_header(player, hand, xba, top):
    """写真・予測打率・チーム内最高Rankの指標"""
    uri = _player_photo(player)
    img = (
        f"<img src='{uri}' alt='{_esc(player)}' class='cb-hero-photo' />"
        if uri
        else "<div class='cb-hero-empty'>写真未登録</div>"
    )
    title = "<div style='font-size:.92rem;font-weight:700;opacity:.92;'>🏅 チーム内最高Rankの指標</div>"
    if top:
        best = (
            f"{title}<div><span class='cb-best-rank-badge'>Team Rank {top['rank_txt']}</span>"
            f"<div style='font-size:1.35rem;font-weight:900;margin-top:10px;'>{_esc(top['name'])}</div></div>"
            f"<div style='font-size:.9rem;opacity:.9;'>"
            f"Average <b>{top['avg']}</b> ／ Team Average <b>{top['team']}</b></div>"
        )
    else:
        best = f"{title}<div style='font-size:.9rem;opacity:.85;'>Rankデータがありません</div>"
    chips = "".join(
        f"<span class='cb-xba-chip'>{t}<b>{v}</b></span>"
        for t, v in (("Rank: ", xba["rank_txt"]), ("Team Average: ", xba["team"]), ("MAX: ", xba["best"]),
                     ("", f"n={xba['n']}"))
    )
    img_col, info_col = st.columns([1.0, 2.4])
    with img_col:
        _html_md(
            f"<div class='cb-hero-card'>{img}<div style='margin-top:8px;color:#fff;font-weight:800;"
            f"text-align:center;'>{_esc(player)}（{hand}打）</div></div>"
        )
    with info_col:
        _html_md(
            "<div class='cb-xba-box'>"
            "<div style='font-size:.95rem;font-weight:700;opacity:.92;'>🎯 予測打率（練習時数値参考）</div>"
            f"<div class='cb-xba-top'><div class='cb-xba-val'>{xba['avg']}</div>"
            f"<div class='cb-xba-meta'>{chips}</div></div></div>"
        )
        _html_md(f"<div class='cb-best-rank-card'>{best}</div>")


def _render_impact_delete(df, player_col, metric, vals):
    """管理者用: 打撃位置プロットのデータ削除"""
    with st.expander("🛠️ 【管理者専用】打撃データの削除（異常プロットの除外）"):
        st.caption("選択した打球データをGitHub上の data.csv から完全に削除します。")
        options = {}
        for (_, row), cond, v in zip(df.iterrows(), _cond_series(df), vals):
            x, y = (pd.to_numeric(row[c], errors="coerce") for c in ("StrikeZoneX", "StrikeZoneY"))
            if pd.notna(x) and pd.notna(y):
                val = f"{v:.3f}" if pd.notna(v) else "-"
                options[f"{row['DateTime']} | {cond} | X:{x:.1f}, Y:{y:.1f} | {metric}:{val}"] = (
                    str(row["DateTime"]), str(row[player_col]), {"StrikeZoneX": x, "StrikeZoneY": y}
                )
        if not options:
            st.info("削除対象にできる打球データがありません。")
            return
        picked = st.multiselect("削除する打球データを選択", list(options), key="admin_del_impact_points")
        if picked and st.button(f"選択した {len(picked)} 件を完全に削除する", type="primary",
                                key="admin_del_impact_btn"):
            with st.spinner("GitHubから削除中..."):
                ok, n, msg = delete_swings(GITHUB_FILE_PATH, [options[p] for p in picked])
            if ok:
                st.success(f"✅ {n} 件の打球データを削除しました。")
                st.cache_data.clear()
                st.rerun()
            st.error(f"❌ 削除に失敗しました: {msg}")


def render_player_course_grid(db_df, model, player_col, player, is_admin=False):
    _html_md(OV_CSS + ZONE_CSS + CB_ZONE_CSS)
    all_df = calculate_xwoba_xba_df(db_df.copy(), model)
    pop_col, info_col = st.columns([1.6, 5.4])
    period, sel_conds, cut = _practice_filter(pop_col, all_df, player, player_col, "course_grid")
    team_df, vdf = cut(all_df), cut(all_df[all_df[player_col] == player])
    if not vdf.empty:
        days = _day_str(vdf)
        period += f"（{days.min()}〜{days.max()}）"
    info_col.caption(f"期間: {period} ／ 条件: {', '.join(sel_conds) or '未選択'} ／ n={len(vdf)}")

    def summary(name):
        return _metric_summary(vdf, team_df, player_col, player, name, f".{_ov_fmt(name)}f")

    items = [summary(m) for m in _get_valid_metrics(vdf)] if not vdf.empty else []
    hand = PLAYER_HANDS.get(player, "右")
    top = min((t for t in items if t["rank"]), key=lambda t: (t["rank"], -t["n"]), default=None)
    _render_course_header(player, hand, summary("xBA"), top)
    if vdf.empty:
        st.warning("⚠️ 一致するデータがありません。")
        return
    st.subheader("Index")
    st.caption(f"{hand}打・捕手目線のコース別Average。黄色の枠が一番良いコースです。")
    zone_df = _inside_negative_x(vdf, player_col)
    for i in range(0, len(items), 3):
        for ui, t in zip(st.columns(3, gap="medium"), items[i : i + 3]):
            grid, count = _zone_stats(zone_df, t["vals"])
            minis = "".join(
                f"<div class='zn-mini' style='background:linear-gradient(145deg,{color},#0f172a)'>"
                f"<div class='t'>{title}</div><div class='v'>{v}</div></div>"
                for title, v, color in (("Average", t["avg"], "#334155"), (t["best_label"], t["best"], "#b91c1c"),
                                        ("Team Average", t["team"], "#1d4ed8"))
            )
            with ui:
                _html_md(
                    f"<div class='zn-frame cb-zone'><div class='zn-head'>"
                    f"<span class='zn-name'>📊 {_esc(t['name'])}</span>"
                    f"<span class='zn-diff'>Rank {t['rank_txt']}</span></div>"
                    f"<div class='zn-minis'>{minis}</div><div class='cb-zone-n'>n={t['n']}</div>"
                    f"{_zone_board_html(t['name'], grid, count, hand=hand)}</div>"
                )
    st.markdown("---")
    st.subheader("📍 打撃位置プロット（インパクトポイント）")
    point = next((t for t in items if t["name"] == "xwOBA"), items[0])
    st.caption(f"色基準: {point['name']} ／ {hand}打者視点")
    st.plotly_chart(_build_impact_point_fig(vdf, point["name"], point["vals"], hand),
                    use_container_width=True, config=NO_BAR)
    if is_admin:
        _render_impact_delete(vdf, player_col, point["name"], point["vals"])


def render_player_angle_speed_tab(db_df, model, player_col, player):
    pdf = calculate_xwoba_xba_df(db_df[db_df[player_col] == player].copy(), model)
    c1, c2 = st.columns([2, 3])
    _, _, cut = _practice_filter(c1, db_df, player, player_col, "angle_tab")
    metric = c2.selectbox("分析指標", _get_valid_metrics(add_blasts_to_df(pdf)), key="m_angle_tab")
    vdf = cut(pdf)
    if vdf.empty:
        st.warning("⚠️ 一致するデータがありません。")
        return
    angle_col, speed_col = _first_col(vdf, ANGLE_COLS), _first_col(vdf, SPEED_COLS)
    if not angle_col or not speed_col or metric not in vdf.columns:
        st.info("打球角度または打球速度のデータがありません。")
        return
    st.subheader(f"📐 打球角度 (3°刻み) × 打球速度 (10km/h刻み) 別 {metric} マップ")
    d = pd.DataFrame({"angle": _to_num(vdf[angle_col]), "speed": _to_num(vdf[speed_col]),
                      "v": _extract_metric_series(vdf, metric)}).dropna()
    d = d[(d["angle"] >= -51) & (d["angle"] < 51) & (d["speed"] >= 30) & (d["speed"] < 180)]
    if d.empty:
        st.info("マップを描画できる打球データがありません。")
        return
    # 1マス＝角度3°×速度10km/h
    g = d.groupby([(d["angle"] // 3 * 3).astype(int), (d["speed"] // 10 * 10).astype(int)])["v"]
    g = g.agg(["mean", "count"]).reset_index()
    fmt = f".{_ov_fmt(metric)}f"
    is_rate = "xwOBA" in metric or "xBA" in metric
    if is_rate:
        lo, hi = 0.0, 0.6 if "xBA" in metric else 0.8
    else:
        lo, hi = float(g["mean"].min()), float(g["mean"].max())
        if lo == hi:
            lo, hi = lo - 1.0, hi + 1.0
    texts = g["mean"].map(lambda v: f"{v:{fmt}}".replace("0.", ".") if is_rate else f"{v:{fmt}}")
    fig = go.Figure([
        go.Barpolar(
            r=[10] * len(g), base=g["speed"], theta=g["angle"] + 1.5, width=[3] * len(g),
            marker=dict(
                color=g["mean"], colorscale="YlOrRd_r" if _is_smaller_better(metric) else "YlOrRd",
                cmin=lo, cmax=hi, line=dict(color="white", width=1.0),
                colorbar=dict(title=dict(text=f"Average {metric}", font=dict(size=14, color="black")),
                              thickness=20, len=0.8, tickfont=dict(size=13, color="black")),
            ),
            hoverinfo="text", name="Block",
            hovertext=[
                f"角度: {r.angle}° 〜 {r.angle + 3}°<br>速度: {r.speed} 〜 {r.speed + 10} km/h<br>"
                f"n={r.count}<br>Average {metric}: {r.mean:{fmt}}"
                for r in g.itertuples(index=False)
            ],
        ),
        go.Scatterpolar(r=g["speed"] + 5, theta=g["angle"] + 1.5, mode="text", text=texts, hoverinfo="skip",
                        showlegend=False, textfont=dict(size=14, color="black", weight="bold")),
    ])
    ticks = list(range(-50, 51, 10))
    fig.update_layout(
        polar=dict(
            sector=[-51, 51],
            radialaxis=dict(visible=True, showticklabels=True, ticks="outside", angle=90,
                            tickfont=dict(size=14, color="black"),
                            title=dict(text="打球速度 (km/h)", font=dict(size=15, color="black"))),
            angularaxis=dict(direction="counterclockwise", period=360, tickmode="array", tickvals=ticks,
                             ticktext=[f"{a}°" for a in ticks], tickfont=dict(size=15, color="black")),
        ),
        margin=dict(l=50, r=50, t=50, b=50), height=950, showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)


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
.cmp-player-box{height:230px;box-sizing:border-box;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:8px;border-radius:12px;background:rgba(15,23,42,.7);border:1px solid rgba(255,255,255,.16)}
.cmp-player-name{font-size:.92rem;font-weight:900;color:#fff;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cmp-player-photo{width:100% !important;max-width:170px !important;height:170px !important;object-fit:cover !important;object-position:top;border-radius:10px;border:2px solid #ef4444;display:inline-block}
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
# 個人分析のコース別: 試合分析と同じデザインを3列に収める
CB_ZONE_CSS = """
<style>
[data-testid="stMainBlockContainer"]{padding-top:6rem !important}
.cb-zone{display:flex;flex-direction:column;padding:14px 14px 16px;margin-bottom:14px}
.cb-zone .zn-name{font-size:1.06rem;line-height:1.3}
.cb-zone .zn-minis{margin-bottom:4px}
.cb-zone .zn-mini{padding:6px 4px}
.cb-zone .zn-mini .v{font-size:1.25rem;white-space:nowrap}
.cb-zone .zn-axis-x{margin-top:auto}
.cb-zone .zn-cell{height:78px}
.cb-zone-n{text-align:right;font-size:.8rem;opacity:.8}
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


def _resolve_metric_in_df(df, metric):
    """「バットスピード (km/h)」のような指標名に合う列名を探す"""
    if df.empty or metric in df.columns:
        return None if df.empty else metric
    return _resolve_col(df.columns, re.sub(r"\s*\(.*?\)", "", metric).strip())


def _metric_fmt(metric):
    if "手の最大スピード" in metric:
        return ".2f"
    return f".{_ov_fmt(metric)}f"


def _goodness(metric, value, row=1):
    """良いほど大きくなる値。優劣を決められない指標は None"""
    if "時間" in metric:
        return -value
    if "アッパースイング度" in metric:
        return -abs(value - UPPER_RANGES[row][0])
    if "打球角度" in metric:
        return -abs(value - 15.0)
    if "手の最大スピード" in metric:
        return -abs(value - 3.1)
    return None if any(k in metric for k in ("角度", "方向", "投球")) else value


def _compare_color(metric, value, ref, row):
    mine, other, fmt = _goodness(metric, value, row), _goodness(metric, ref, row), _metric_fmt(metric)
    if mine is None:
        return "#cbd5e1", "#111827"
    if f"{value:{fmt}}" == f"{ref:{fmt}}" or mine == other:
        return "#f1f5f9", "#111827"
    scale = next((s for k, s in COMPARE_SCALES if k in metric), max(abs(ref) * 0.08, 1e-9))
    strength = 0.18 + 0.82 * min(abs(mine - other) / scale, 1.0)
    base = (220, 38, 38) if mine > other else (29, 78, 216)
    r, g, b = (int(255 + (c - 255) * strength) for c in base)
    return f"rgb({r},{g},{b})", "#fff" if strength > 0.55 else "#111827"


def _zone_stats(df, vals):
    """9分割の (平均, 件数)"""
    total, count = np.zeros((3, 3)), np.zeros((3, 3), dtype=int)
    if "StrikeZoneX" not in df.columns or "StrikeZoneY" not in df.columns:
        return total, count
    work = pd.DataFrame({"x": _to_num(df["StrikeZoneX"]), "y": _to_num(df["StrikeZoneY"]), "v": vals})
    for x, y, v in work.replace([np.inf, -np.inf], np.nan).dropna().itertuples(index=False):
        cell = _zone_row(y), 0 if x < SZ_X_TH1 else 1 if x <= SZ_X_TH2 else 2
        total[cell] += v
        count[cell] += 1
    return np.divide(total, count, out=np.zeros((3, 3)), where=count > 0), count


def _zone_board_html(metric, grid, count, ref=None, neutral=False, hand="右"):
    """9分割図。ref（比較相手の平均と件数）を渡すと、差で色分けする"""
    fmt, u = _metric_fmt(metric), _pct(metric)
    is_rate = "xwOBA" in metric or "xBA" in metric
    best = None
    if ref is None and not neutral and (count > 0).sum() >= 2:
        scored = {rc: _goodness(metric, grid[rc], rc[0]) for rc in np.ndindex(3, 3) if count[rc]}
        scored = {rc: g for rc, g in scored.items() if g is not None}
        best = max(scored, key=scored.get, default=None)
    cols = [2, 1, 0] if hand == "左" else [0, 1, 2]
    html = (
        "<div class='zn-axis-x'><div></div>" + "".join(f"<div>{'内中外'[c]}</div>" for c in cols)
        + "</div><div class='zn-board'>"
    )
    for r, height in enumerate("高中低"):
        html += f"<div class='zn-axis-y'>{height}</div>"
        for c in cols:
            if count[r, c] == 0:
                html += "<div class='zn-cell empty'><b>–</b></div>"
                continue
            v, extra = grid[r, c], ""
            if neutral:
                bg, fg = "#e2e8f0", "#111827"
            elif ref is None:
                bg, fg = get_color(v, metric, row_idx=r)
            elif ref[1][r, c]:
                bg, fg = _compare_color(metric, v, ref[0][r, c], r)
                extra = f"<i>{v - ref[0][r, c]:+{fmt}}{u}</i>"
            else:
                bg, fg, extra = "#94a3b8", "#111827", "<i>比較なし</i>"
            txt = f"{v:{fmt}}{u}"
            if is_rate:
                txt = txt.replace("0.", ".", 1)
            html += (
                f"<div class='zn-cell{' hot' if best == (r, c) else ''}' style='background:{bg};color:{fg}'>"
                f"<b>{txt}</b>{extra}<i>n={count[r, c]}</i></div>"
            )
    return html + "</div>"


def _build_side(title, df, metric, hand="右"):
    """1人分の平均・件数・9分割"""
    side = dict(title=title, avg=None, n=0, grid=None, count=None, sub="", hand=hand)
    col = _resolve_metric_in_df(df, metric)
    if col is None:
        return side
    vals = _extract_metric_series(df, col).replace([np.inf, -np.inf], np.nan).dropna()
    if vals.empty:
        return side
    grid, count = _zone_stats(df.loc[vals.index], vals)
    return {**side, "avg": vals.mean(), "n": len(vals), "grid": grid, "count": count}


def _build_group_side(title, df, player_col, players, metric, hand="右"):
    """複数選手の平均（選手ごとの平均の平均）"""
    sides = [_build_side(p, df[df[player_col] == p], metric) for p in players]
    sides = [s for s in sides if s["avg"] is not None]
    if not sides:
        return _build_side(title, pd.DataFrame(), metric, hand)
    grids, counts = np.stack([s["grid"] for s in sides]), np.stack([s["count"] for s in sides])
    members = (counts > 0).sum(axis=0)
    return dict(
        title=title, avg=float(np.mean([s["avg"] for s in sides])), n=sum(s["n"] for s in sides),
        grid=np.divide(grids.sum(axis=0), members, out=np.zeros((3, 3)), where=members > 0),
        count=counts.sum(axis=0), sub=f"{len(sides)}名", hand=hand,
    )


def _top_players(df, player_col, metric, size=5):
    col = _resolve_metric_in_df(df, metric)
    if col is None:
        return []
    vals = _extract_metric_series(df, col).replace([np.inf, -np.inf], np.nan)
    is_upper = UPPER_KEY in metric
    if is_upper:
        vals = upper_hit_series(vals, _zone_y(df))
    g = vals.dropna().groupby(df[player_col]).agg(["mean", "count"])
    enough = g[g["count"] >= HOME_MIN_SWINGS_DEFAULT]
    means = (g if enough.empty else enough)["mean"]
    score = means if is_upper else means.map(lambda v: _goodness(metric, v))
    return score.dropna().sort_values(ascending=False).head(size).index.tolist()


def _zone_panel_html(side, metric, ref=None, neutral=False, lead=False):
    title, hand = f"{_esc(side['title'])}（{side['hand']}打）", side["hand"]
    if side["avg"] is None:
        return (
            f"<div class='zn-panel'><div class='zn-title'>{title}</div>"
            f"<div class='zn-none'>該当データがありません</div></div>"
        )
    sub = f"{side['sub']}・" if side["sub"] else ""
    return (
        f"<div class='zn-panel{' lead' if lead else ''}'><div class='zn-title'><span>{title}</span>"
        f"{'''<span class='zn-lead'>LEAD</span>''' if lead else ''}</div>"
        f"<div class='zn-avg'><small>Average</small><b>{side['avg']:{_metric_fmt(metric)}}{_pct(metric)}</b>"
        f"<span>{sub}n={side['n']}</span></div>"
        f"{_zone_board_html(metric, side['grid'], side['count'], ref, neutral, hand=hand)}</div>"
    )


def _compare_frame_html(left, right, metric, right_is_base=False):
    """左右2人（または選手とチーム）の9分割を並べた枠"""
    leads, diff_html, fmt = [False, False], "", _metric_fmt(metric)
    if left["avg"] is not None and right["avg"] is not None:
        diff_html = f"<span class='zn-diff'>差 {left['avg'] - right['avg']:+{fmt}}{_pct(metric)}</span>"
        a, b = _goodness(metric, left["avg"]), _goodness(metric, right["avg"])
        tie = f"{left['avg']:{fmt}}" == f"{right['avg']:{fmt}}"
        if a is not None and not tie and UPPER_KEY not in metric:
            leads = [a > b, b > a and not right_is_base]
    ref_l, ref_r = (None if s["avg"] is None else (s["grid"], s["count"]) for s in (right, left))
    return (
        f"<div class='zn-frame'><div class='zn-head'>"
        f"<span class='zn-name'>📊 {_esc(metric)}</span>{diff_html}</div><div class='zn-pair'>"
        f"{_zone_panel_html(left, metric, ref=ref_l, lead=leads[0])}"
        f"{_zone_panel_html(right, metric, None if right_is_base else ref_r, right_is_base, leads[1])}"
        f"</div></div>"
    )


def _player_face_html(player, caption, side=""):
    uri = _player_photo(player)
    img = f"<img src='{uri}' alt='{_esc(player)}'/>" if uri else "<div class='ph'>⚾</div>"
    return f"<div class='zn-face {side}'>{img}<div><small>{_esc(caption)}</small>{_esc(player)}</div></div>"


LEGEND_HTML = (
    "<div class='zn-legend'><span style='--c:#dc2626'>比較相手より良い</span>"
    "<span style='--c:#1d4ed8'>比較相手より劣る</span><span style='--c:#f1f5f9'>互角</span>"
    "<span style='--c:#cbd5e1'>優劣なし・基準側</span>（色が濃いほど差が大きい）</div>"
)

def _keep_choice(key, options):
    """選択中の値が選択肢から消えていたら、先頭の値に戻す"""
    if st.session_state.get(key) not in options:
        st.session_state[key] = options[0]


def render_compare_tab(db_df, db_game, model, login_player=None):
    _html_md(OV_CSS + ZONE_CSS)
    _html_md("<div class='zn-h'>⚔️ 比較分析</div>")
    if db_df.empty:
        st.info("該当年の練習データがまだ登録されていません。")
        return
    player_col = _player_col(db_df)
    players = _order_players_with_login(db_df[player_col].dropna().unique(), login_player)
    if not players:
        st.info("対象選手データがありません。")
        return
    modes = ["練習 vs 試合", "他の選手・チーム"]
    is_same = st.session_state.get("compare_mode", modes[0]) == modes[0]
    with st.container(key="zn_select"):
        ui = st.columns([2, 3, 2] if is_same else [1.9, 1.7, 1.6, 1.7, 1.9, 1.4])
    ui[0].radio("比較モード", modes, key="compare_mode")
    if is_same:
        _render_compare_same(ui, db_df, db_game, model, player_col, players)
    else:
        _render_compare_other(ui, db_df, model, player_col, players)


def _render_compare_same(ui, db_df, db_game, model, player_col, players):
    """同じ選手の練習と試合を比べる"""
    _keep_choice("same_player_sel", players)
    player = ui[1].selectbox("👤 選手を選択", players, key="same_player_sel")
    n_days = PERIOD_DAYS[ui[2].selectbox("📅 期間", PERIODS, index=1, key="cmp_period")]
    hand = PLAYER_HANDS.get(player, "右")

    def load(df):
        col = _player_col(df)
        t = calculate_xwoba_xba_df(_with_course_xy(df[df[col] == player].copy()), model)
        return add_blasts_to_df(latest_days(t, col, n_days))

    practice = _inside_negative_x(load(db_df), player_col)
    game = load(db_game) if not db_game.empty else db_game
    _html_md(
        f"<div class='zn-vs'>{_player_face_html(player, f'PRACTICE 練習（{hand}打）')}"
        f"<div class='zn-vsmark'>VS</div>{_player_face_html(player, f'GAME 試合（{hand}打）', 'r')}</div>"
        + LEGEND_HTML
    )

    def show(metric):
        sides = (_build_side(t, df, metric, hand) for t, df in (("練習", practice), ("試合", game)))
        _html_md(f"<div class='zn-row one'>{_compare_frame_html(*sides, metric)}</div>")

    fixed = ["バットスピード (km/h)", "スイング時間 (秒)", "アッパースイング度 (°)"]
    for metric in fixed:
        show(metric)
    extra = [m for m in _get_valid_metrics(practice) if m not in fixed]
    if extra:
        show(st.selectbox("➕ 追加で比較する指標を選択（1つ）", extra, key="same_custom_metric"))


def _render_compare_other(ui, db_df, model, player_col, players):
    """選手Aと、他の選手・Team Average・Team Top5を比べる"""
    _keep_choice("cmp_pa", players)
    player_a = ui[1].selectbox("🔴 選手A", players, key="cmp_pa")
    opp = ui[2].selectbox("🆚 比較対象", ["他の選手", "Team Average", "Team Top5"], key="cmp_opp")
    is_player = opp == "他の選手"
    if is_player:
        others = [p for p in players if p != player_a]
        if not others:
            st.info("比較するには2名以上の選手データが必要です。")
            return
        _keep_choice("cmp_pb", others)
        player_b = ui[3].selectbox("🔵 選手B", others, key="cmp_pb")
    n_days = PERIOD_DAYS[ui[5].selectbox("📅 期間", PERIODS, index=1, key="cmp_period")]
    df = latest_days(calculate_xwoba_xba_df(db_df.copy(), model), player_col, n_days)
    df = _inside_negative_x(add_blasts_to_df(df), player_col)
    metric = ui[4].selectbox("📊 比較する指標", _get_valid_metrics(df), key="cmp_other_metric")
    means = _hex_means(df, player_col, _zone_y(df))
    hand_a, note = PLAYER_HANDS.get(player_a, "右"), ""
    left = _build_side(player_a, df[df[player_col] == player_a], metric, hand_a)
    if is_player:
        hand_b = PLAYER_HANDS.get(player_b, "右")
        name_b, icon, group = f"{player_b}（{hand_b}打）", "⚾", [player_b]
        right = _build_side(player_b, df[df[player_col] == player_b], metric, hand_b)
    elif opp == "Team Average":
        name_b, icon, group = opp, "👥", players
        right = _build_group_side(opp, df, player_col, players, metric, hand_a)
    else:
        top = _top_players(df, player_col, metric)
        name_b, icon, group = f"Team Top{len(top) or 5}", "🏆", top or players
        right = _build_group_side(opp, df, player_col, top, metric, hand_a)
        note = "Top5: " + " ／ ".join(top) if top else "この指標は優劣を決められないため、Top5は表示できません。"
    ui = st.columns([1.0, 1.8, 0.45, 1.8, 1.0], vertical_alignment="top")
    for photo_ui, hex_ui, names, title, mark, uri, color, rgb in (
        (ui[0], ui[1], [player_a], f"{player_a}（{hand_a}打）", "⚾", _player_photo(player_a), "#ef4444", "239,68,68"),
        (ui[4], ui[3], group, name_b, icon, _player_photo(player_b) if is_player else "", "#3b82f6", "59,130,246"),
    ):
        side = "a" if photo_ui is ui[0] else "b"
        img = f"<img src='{uri}' class='cmp-player-photo {side}'/>" if uri else f"<div class='cmp-player-empty'>{mark}</div>"
        with photo_ui:
            _html_md(f"<div class='cmp-player-box'><div class='cmp-player-name'>{_esc(title)}</div>{img}</div>")
        with hex_ui:
            scores = _hex_scores([m.reindex(names).mean() for m in means])
            st.plotly_chart(_build_mini_hex_fig(scores, color, f"rgba({rgb},0.28)"), use_container_width=True,
                            config=NO_BAR, key=f"cmp_hex_{side}")
    with ui[2]:
        _html_md("<div class='zn-vsmark' style='line-height:230px'>VS</div>")
    _html_md(f"{LEGEND_HTML}<div class='zn-row one'>{_compare_frame_html(left, right, metric, not is_player)}</div>")
    if note:
        st.caption(note)


# =========================================================
# 🏟️ 試合分析
# =========================================================
def _game_card_html(metric, player_df, team_df, player_col, view_mode, hand="右"):
    """試合の9分割図（全体・0,1ストライク・2ストライクの平均つき）"""
    fmt, u = _metric_fmt(metric), _pct(metric)

    def part(df, mode):
        if mode == "全状況":
            return df
        return df[(df["_strike"] == 2) == (mode == "2ストライク")]

    def txt(side):
        return "-" if side["avg"] is None else f"{side['avg']:{fmt}}{u}"

    minis = ""
    for title, mode, color in (("全体", "全状況", "#334155"), ("0,1ストライク", "0,1ストライク", "#1d4ed8"),
                               ("2ストライク", "2ストライク", "#b91c1c")):
        mine, t = _build_side("", part(player_df, mode), metric), part(team_df, mode)
        team = _build_group_side("", t, player_col, t[player_col].dropna().unique(), metric)
        minis += (
            f"<div class='zn-mini' style='background:linear-gradient(145deg,{color},#0f172a)'>"
            f"<div class='t'>{title}</div><div class='v'>{txt(mine)}</div>"
            f"<div class='s'>Team {txt(team)}</div><div class='s'>n={mine['n']}</div></div>"
        )
    shown = _build_side("", part(player_df, view_mode), metric)
    board = (
        _zone_board_html(metric, shown["grid"], shown["count"], hand=hand)
        if shown["avg"] is not None
        else "<div class='zn-none'>該当データがありません</div>"
    )
    return (
        f"<div class='zn-frame'><div class='zn-head'><span class='zn-name'>📊 {_esc(metric)}（{hand}打・捕手目線）</span>"
        f"<span class='zn-diff'>{_esc(view_mode)}</span></div><div class='zn-minis'>{minis}</div>{board}</div>"
    )


def render_game_tab(db_game, model, player, tables=None):
    _html_md(OV_CSS + ZONE_CSS + GD_CSS)
    _html_md("<div class='zn-h'>🏟️ 試合分析</div>")
    _html_md(
        f"<div class='zn-vs' style='justify-content:space-between'>{_player_face_html(player, 'GAME 試合')}"
        f"<div style='font-size:.75rem;opacity:.85;text-align:right'>{PLAYER_HANDS.get(player, '右')}打者の視点（捕手目線）<br>"
        f"選手の切り替えは左上の「☰」から</div></div>"
    )
    tab_swing, tab_stats = st.tabs(["スイングデータ", "試合成績"])
    with tab_swing:
        render_game_swing_tab(db_game, model, player)
    with tab_stats:
        render_game_stats_tab(tables, player)


def render_game_swing_tab(db_game, model, player):
    if db_game.empty:
        st.info("この年の試合スイングデータが登録されていません。")
        return
    player_col = _player_col(db_game)
    # 1列目=対戦相手、3列目=ストライクカウント
    day = db_game["DateTime"].astype(str).str[:10]
    all_g = _with_course_xy(db_game).assign(
        _strike=pd.to_numeric(db_game.iloc[:, 2], errors="coerce"),
        _day=pd.to_datetime(day, format="%Y-%m-%d", errors="coerce"),
        _match=db_game.iloc[:, 0].astype(str) + " (" + day + ")",
    )
    all_g = calculate_xwoba_xba_df(all_g.dropna(subset=["_day"]), model)
    days = all_g.loc[all_g[player_col] == player, "_day"]
    if days.empty:
        st.warning(f"{player} の試合スイングデータがありません。")
        return
    c1, c2, c3 = st.columns(3)
    spans = {"直近3ヶ月": 90, "直近6ヶ月": 180, "直近1年間": 365}
    period = c1.selectbox(
        "📅 期間", ["最新30日分", "最新の1日", "最新7日分", *spans, "全期間", "日付を直接指定"],
        key="period_preset_tab4",
    )
    first, latest = days.min(), days.max()
    if period in PERIOD_DAYS:
        pool = latest_days(all_g, player_col, PERIOD_DAYS[period], day_col="_day")
    else:
        lo, hi = latest, latest
        if period in spans:
            lo = latest - pd.Timedelta(days=spans[period])
        elif period == "日付を直接指定":
            lo = first
            span = (first.date(), latest.date())
            picked = st.date_input("📅 期間を直接指定", value=span, min_value=span[0], max_value=span[1],
                                   key="date_range_tab4")
            if len(picked) == 2:
                lo, hi = map(pd.Timestamp, picked)
        pool = all_g[all_g["_day"].between(lo, hi)]

    def mine():
        return pool[pool[player_col] == player]

    if mine().empty:
        st.warning("選択された期間に一致するデータがありません。")
        return
    cats = ["全試合"] + sorted(mine()["試合区別"].dropna().unique())
    category = c2.selectbox("試合種別を選択", cats, key="cat_tab4")
    if category != "全試合":
        pool = pool[pool["試合区別"] == category]
    matches = ["全試合合計"] + sorted(mine()["_match"].unique(), reverse=True)
    match = c3.selectbox("試合（対戦相手）を選択", matches, key="match_tab4")
    if match != "全試合合計":
        pool = pool[pool["_match"] == match]
    pool = pool.assign(**{BLASTS_COL: compute_blasts_series(pool, player_col)})
    me, hand = mine(), PLAYER_HANDS.get(player, "右")
    view_mode = st.radio("9分割図に表示する状況", ["全状況", "0,1ストライク", "2ストライク"], horizontal=True,
                         key="game_view_mode")
    metrics = _get_valid_metrics(me)
    st.subheader("指標一覧")
    st.caption("各ブロックの「詳細」ボタンを押すと、その指標の9分割図が大きく表示されます。")
    for i in range(0, len(metrics), 3):
        row = metrics[i : i + 3]
        for ui, name in zip(st.columns(3, gap="medium"), row):
            t = _metric_summary(me, pool, player_col, player, name, _metric_fmt(name))
            stats = ((t["best_label"], t["best"]), ("Rank", t["rank_txt"]), ("Team Average", t["team"]))
            with ui:
                _html_md(
                    f"<div class='gm-block'><div class='gm-block-title'>{_esc(name)}</div>"
                    f"<div class='gm-block-avg'>{t['avg']}</div><div class='gm-block-grid'>"
                    + "".join(f"<div class='gm-stat'><small>{k}</small><b>{v}</b></div>" for k, v in stats)
                    + "</div></div>"
                )
                _toggle_button("game_open_metric", name, f"gm_btn_{name}",
                               "▼ 詳細（9分割図を表示）", "▲ 詳細を閉じる")
        name = st.session_state.get("game_open_metric")
        if name in row:
            _html_md(f"<div class='zn-row one'>{_game_card_html(name, me, pool, player_col, view_mode, hand)}</div>")
    with st.expander("📑 打席データを表で見る"):
        st.dataframe(me.drop(columns=["_strike", "_day", "_match"]), use_container_width=True)


# =========================================================
# 📊 ミート力早見表（管理者限定）
# =========================================================
def render_admin_meat_table_tab(db_df, db_game, selected_year):
    st.title("📊 ミート力早見表（管理者限定）")
    st.caption(
        "1球ごとに「打球速度」「バットスピード」「投球速度」の3つが揃っている打球のみを対象に、"
        "比率 = 打球速度 ÷ (バットスピード × 1.23 + 投球速度 × 0.23) がしきい値超の打球と除外後のミート力を集計します。"
    )
    sources = {"練習データ (data.csv)": ["練習"], "試合データ (game_data.csv)": ["試合"],
               "練習＋試合 合算": ["練習", "試合"]}
    src = sources[st.radio("対象データ", list(sources), horizontal=True, key="admin_meat_src")]
    dfs = [
        df.assign(_source=name)
        for name, df in (("練習", db_df), ("試合", db_game))
        if name in src and not df.empty
    ]
    if not dfs:
        st.info(f"{selected_year}年の対象データがありません。")
        return
    d = pd.concat(dfs, ignore_index=True)
    player_col = _player_col(d)
    cols = [_resolve_col(d.columns, k) for k in ("打球速度", "バットスピード", "投球速度")]
    if not all(cols) or SQUARED_UP_RATIO not in d.columns:
        st.error("打球速度・バットスピード・投球速度の列が見つかりません。")
        return
    d["_ratio"], d["_sq"] = _to_num(d[SQUARED_UP_RATIO]), _to_num(d[SQUARED_UP])
    d = d.dropna(subset=[player_col, "_ratio", "_sq"])
    d = d[~d[player_col].astype(str).str.contains("練習", na=False)]
    if d.empty:
        st.info("3指標が揃っている有効打球データがありません。")
        return
    limit = st.slider("除外しきい値（比率 % 超）", min_value=100, max_value=150, value=110, step=1,
                      key="admin_meat_thresh")
    d["_over"] = d["_ratio"] > limit / 100.0

    def summarize(g):
        clean = g[~g["_over"]]
        before, after = g["_sq"].mean(), clean["_sq"].mean()
        return {
            "有効打球数": len(g),
            **{f"{p}%以上 件数": int((g["_ratio"] >= p / 100).sum()) for p in (85, 90, 95)},
            f"{limit}%超 件数": int(g["_over"].sum()),
            f"{limit}%超 割合(%)": round(g["_over"].mean() * 100.0, 1),
            "除外前 ミート力(%)": round(before, 1),
            "除外後 ミート力(%)": round(after, 1),
            "変化量(後-前)": round(after - before, 1),
            "最大比率(%)": round(g["_ratio"].max() * 100.0, 1),
        }

    table = pd.DataFrame([
        {"選手": p, **summarize(d[d[player_col] == p])}
        for p in sort_players_by_number(d[player_col].unique())
    ])
    total, ui = summarize(d), st.columns(6)
    ui[0].metric("有効打球数（3指標揃い）", f"{len(d):,}")
    for u, p in zip(ui[1:4], (85, 90, 95)):
        u.metric(f"{p}%以上", f"{total[f'{p}%以上 件数']:,}球")
    ui[4].metric(f"{limit}%超 打球数", f"{total[f'{limit}%超 件数']:,} ({total[f'{limit}%超 割合(%)']:.1f}%)")
    after = total["除外後 ミート力(%)"]
    ui[5].metric("除外後 全体ミート力", "-" if pd.isna(after) else f"{after:.1f}%")
    st.dataframe(table, use_container_width=True, hide_index=True)
    st.download_button(
        "早見表CSVをダウンロード", data=table.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"meat_power_summary_{selected_year}_{limit}pct.csv", mime="text/csv",
    )
    with st.expander(f"{limit}%超になった打球の内訳を確認・削除"):
        over = d[d["_over"]].copy()
        if over.empty:
            st.info(f"{limit}%超の打球はありません。")
            return
        over["比率(%)"] = (over["_ratio"] * 100.0).round(1)
        over = over.sort_values("比率(%)", ascending=False).reset_index(drop=True)
        st.dataframe(over[["DateTime", "_source", player_col, *cols, "比率(%)"]],
                     use_container_width=True, hide_index=True)
        st.markdown("---")
        st.markdown("##### 🗑️ 打球データを選択して削除（GitHubから完全削除）")
        if int(selected_year) >= SWING_FROM_DETAIL_YEAR:
            st.caption("試合の打球は「データ登録」で試合データを上書きして修正してください（ここでは練習のみ削除できます）。")
            over = over[over["_source"] == "練習"]
        options = {}
        for i, row in over.iterrows():
            nums = [_to_num(over[c])[i] for c in cols]
            ev, bat, pitch = (f"{v:.1f}" if pd.notna(v) else "-" for v in nums)
            label = (
                f"[{i + 1}] {row['_source']} | {row['DateTime']} | {row[player_col]} | "
                f"打球:{ev} / バット:{bat} / 投球:{pitch} | 比率:{row['比率(%)']:.1f}%"
            )
            values = dict(zip(("打球速度", "バットスピード", "投球速度"), nums))
            options[label] = (row["_source"], (str(row["DateTime"]), str(row[player_col]), values))
        picked = st.multiselect("削除する打球データを選択", list(options), key="admin_meat_del_select")
        if picked and st.button(f"選択した {len(picked)} 件を完全に削除する", type="primary",
                                key="admin_meat_del_btn"):
            counts, failed = {}, False
            with st.spinner("GitHubから削除中..."):
                for name, path in (("練習", GITHUB_FILE_PATH), ("試合", GITHUB_GAME_FILE_PATH)):
                    ok, counts[name], msg = delete_swings(path, [options[p][1] for p in picked if options[p][0] == name])
                    if not ok:
                        failed = True
                        st.error(f"❌ {name}データの削除に失敗: {msg}")
            if not failed:
                st.success(
                    f"✅ 合計 {sum(counts.values())} 件（練習: {counts['練習']}件 / 試合: {counts['試合']}件）を削除しました。"
                )
                st.cache_data.clear()
                st.rerun()


HERO_CSS = """
<style>
.ph{position:relative;overflow:hidden;border-radius:16px;height:148px;margin:0 0 8px;color:#fff;
  background:linear-gradient(112deg,#e60012 0 1.1%,transparent 1.1% 1.9%,#e60012 1.9% 2.3%,transparent 2.3%),
  linear-gradient(112deg,#0a0a0c 62%,#b8000f 62.1%,#5c0008 100%);background-origin:border-box;border:1px solid rgba(255,255,255,.12)}
.ph-text{position:absolute;left:54px;top:50%;transform:translateY(-50%)}
.ph-en,.ph-num b{font-family:"Avenir Next","Futura","Segoe UI","Arial Black",sans-serif;
  font-style:italic;font-weight:900;line-height:1;white-space:nowrap}
.ph-en{font-size:clamp(1.5rem,4.2vw,3.3rem)}
.ph-en b{color:#ff2a3a;font-weight:900}
.ph-ja{margin-top:12px;font-size:1.05rem;font-weight:700;letter-spacing:.32em;color:#e2e8f0}
.ph-num{position:absolute;right:30px;top:50%;transform:translateY(-50%);text-align:right}
.ph-num b{display:block;font-size:5.4rem;letter-spacing:-.03em}
.ph-num span{display:block;margin-top:4px;font-size:1.05rem;font-weight:800;letter-spacing:.08em}
@media (max-width:700px){.ph{height:112px}.ph-en{font-size:1.18rem}.ph-text{left:26px}.ph-ja{letter-spacing:.14em;font-size:.84rem}
  .ph-num{right:12px}.ph-num b{font-size:2.8rem}.ph-num span{font-size:.74rem;letter-spacing:0}}
</style>
"""


def _personal_hero_html(player):
    m = re.match(r"^#(\d+)\s*(.*)$", str(player or ""))
    num = (
        f"<div class='ph-num'><b>{m.group(1)}</b><span>{_esc(m.group(2))}</span></div>"
        if m
        else ""
    )
    return (
        f"{HERO_CSS}<div class='ph'><div class='ph-text'>"
        "<div class='ph-en'>BATTING <b>ANALYSIS</b></div>"
        f"<div class='ph-ja'>個人打撃分析</div></div>{num}</div>"
    )

# =========================================================
# 📝 データ登録（練習）
# =========================================================
def render_practice_register(current_db):
    file = st.file_uploader("CSVファイルをアップロード", type="csv")
    if not file:
        return
    raw = pd.read_csv(file, header=None, dtype=str)
    head = next((i for i in range(min(30, len(raw))) if "DateTime" in str(raw.iloc[i].values)), None)
    if head is None:
        st.error("見出しの行（「DateTime」）が見つかりませんでした。")
        return
    new = raw.iloc[head + 1 :].copy()
    new.columns = [str(c).strip() for c in raw.iloc[head]]
    new[COND_COL] = raw.iloc[head + 1 :, 20] if raw.shape[1] > 20 else "未設定"  # U列
    new = new.dropna(subset=["DateTime"])
    player = st.selectbox("登録選手を選択", [""] + sort_players_by_number(PLAYERS))
    if not st.button("GitHubに保存"):
        return
    if not player:
        st.error("選手を選択してください。")
        return
    new["Player Name"] = player
    merged = pd.concat([current_db, new], ignore_index=True)
    ok, msg = save_to_github(merged.drop_duplicates(subset=["DateTime", "Player Name"], keep="last"), GITHUB_FILE_PATH)
    if ok:
        st.success("保存成功！")
        st.cache_data.clear()
        st.rerun()
    st.error(msg)


# =========================================================
# 🚀 アプリケーション本体
# =========================================================
P_HOME, P_PERSONAL, P_COMPARE, P_GAME = "🏠 ホーム", "👤 個人分析", "⚔️ 比較分析", "🏟️ 試合分析"
P_REGISTER, P_MANUAL = "📝 データ登録", "✍️ 育成データ入力"
P_CATCHER, P_MEAT_TABLE = "🧤 捕手データ入力", "📊 ミート力早見表"


def render_login():
    st.title("⚾️ TOYOTA BASEBALL CLUB")
    val = st.text_input("PASSWORD", type="password")
    if not st.button("LOGIN"):
        return
    if val not in (PW, "3335", ADMIN_PW) and val not in PW_TO_PLAYER:
        st.error("パスワードが正しくありません")
        return
    player = PW_TO_PLAYER.get(val)
    st.session_state.update(ok=True, password=val, login_player=player, _shuffle_home_strip=True)
    if player:
        for key in ("_sel_player", "sidebar_personal_player", "_sel_game_player", "sidebar_game_player"):
            st.session_state[key] = player
    st.rerun()


def _only_players(df, players=None):
    """「練習」の行を除き、players があればその選手だけに絞る"""
    if df.empty:
        return df
    names = df[_player_col(df)]
    keep = ~names.astype(str).str.contains("練習", na=False)
    return df[keep & names.isin(players)] if players else df[keep]


def load_year_data(year):
    """選んだ年の (練習データ, 試合スイングデータ, 試合成績の表) と、全期間の練習データ"""
    practice_all = add_squared_up(load_data_from_github(GITHUB_FILE_PATH))
    try:
        tables, swing = load_game_tables(year)
    except Exception as e:
        tables, swing = build_game_tables(None), pd.DataFrame()
        st.warning(f"試合成績データを読み込めませんでした。時間をおいて再読み込みしてください。（{e}）")
    try:
        inputs = {"manual": load_manual_data(), "catcher": load_catcher_data()}
        tables = {**tables, **{k: t[t["日付"].str[:4] == year] for k, t in inputs.items()}}
    except Exception as e:
        st.warning(f"育成データの入力値を読み込めませんでした。（{e}）")
    if int(year) >= SWING_FROM_DETAIL_YEAR:
        game = add_squared_up(swing)
    else:
        game = _filter_df_by_year(add_squared_up(load_data_from_github(GITHUB_GAME_FILE_PATH)), year)
    return _filter_df_by_year(practice_all, year), game, tables, practice_all


def _select_player(options, key, memory_key, login_player):
    """選手の選択欄。ページを移っても前に選んだ選手を覚えておく"""
    if st.session_state.get(key) not in options:
        prev = _resolve_player_option(st.session_state.get(memory_key) or login_player, options)
        st.session_state[key] = prev if prev in options else options[0]
    chosen = st.selectbox("👤 分析する選手を選択", options, key=key)
    chosen = None if chosen == NO_PLAYER else chosen
    st.session_state[memory_key] = chosen
    return chosen


def main():
    model, login_player = load_knn_model(), st.session_state["login_player"]
    is_admin = st.session_state["password"] == ADMIN_PW
    _html_md(NAV_CSS + EQ_CSS)
    with st.sidebar:
        year = st.radio("年度", YEARS, horizontal=True, key="sidebar_year_select", label_visibility="collapsed")
        st.markdown("### ⚾️ TOYOTA BASEBALL")
    practice, game, tables, practice_all = load_year_data(year)
    only = None
    if st.session_state["password"] == "3335":
        only = ["#33 網谷 圭将", "#35 永濱 晃汰"]
        tables = {k: t[t["player"].isin(only)] if "player" in t.columns else t for k, t in tables.items()}
        tables["opp"] = pd.DataFrame()  # 2選手だけの表示ではチームの課題を出さない
    practice, game = _only_players(practice, only), _only_players(game, only)

    pages = [P_HOME, P_PERSONAL, P_COMPARE]
    pages += ([P_REGISTER, P_MANUAL, P_CATCHER, P_MEAT_TABLE] if is_admin else []) + [P_GAME]
    names = [] if practice.empty else _order_players_with_login(
        practice[_player_col(practice)].dropna().unique(), login_player
    )
    options = names if login_player and names else [NO_PLAYER] + names
    pending = st.session_state.pop("_pending_nav", None)
    if pending:  # ホームの写真の「個人分析へ」から移動
        st.session_state["nav_page"], player = pending
        st.session_state["_sel_player"] = _resolve_player_option(player, names)
        st.session_state["p_view"] = "全項目一覧"
        st.session_state.pop("sidebar_personal_player", None)
    _keep_choice("nav_page", pages)

    player = None
    with st.sidebar:
        if login_player:
            st.caption(f"ログイン中: **{login_player}**")
        page = st.radio("メニュー", pages, key="nav_page", label_visibility="collapsed")
        if page == P_PERSONAL and names:
            player = _select_player(options, "sidebar_personal_player", "_sel_player", login_player)
        if page == P_GAME:
            found = set() if game.empty else set(game[_player_col(game)].dropna())
            if not tables["appear"].empty:  # 投手など選手一覧にいない人は選択肢に出さない
                found |= set(tables["appear"]["player"]) & set(PLAYERS)
            if found:
                player = _select_player(_order_players_with_login(sorted(found), login_player),
                                        "sidebar_game_player", "_sel_game_player", login_player)
    if st.session_state.get("_last_nav_page") != page:
        st.session_state.update(_last_nav_page=page, _shuffle_home_strip=True)

    pick_note = "左上の「☰」メニューを開き、サイドバーから選手を選択してください。"
    if page == P_HOME:
        render_home_tab(practice, model, is_admin, login_player, tables)
    elif page == P_PERSONAL:
        _html_md(_personal_hero_html(player))
        if practice.empty:
            st.info(f"{year}年の練習データがまだ登録されていません。")
        elif not player:
            st.info(pick_note)
        else:
            col = _player_col(practice)
            view = st.radio("表示", ["全項目一覧", "コース別分析", "打球角度×速度マップ"], horizontal=True, key="p_view")
            if view == "全項目一覧":
                render_player_overview(practice, model, player, game, tables)
            elif view == "コース別分析":
                render_player_course_grid(practice, model, col, player, is_admin)
            else:
                render_player_angle_speed_tab(practice, model, col, player)
    elif page == P_COMPARE:
        render_compare_tab(practice, game, model, login_player)
    elif page == P_REGISTER:
        st.title("🔴 データ登録")
        st.warning("⚠️ 「練習用データ」は練習タブへ、「試合用データ」は試合タブへ反映されます。")
        kind = st.radio("登録先を選択", ["練習用データ (CSV)", "試合用データ (Excel・CSV)"])
        if "試合用" in kind:
            render_game_register()
        else:
            render_practice_register(practice_all)
    elif page == P_CATCHER:
        render_catcher_input(year, tables)
    elif page == P_MANUAL:
        render_manual_input(year)
    elif page == P_MEAT_TABLE:
        render_admin_meat_table_tab(practice, game, year)
    elif player:
        render_game_tab(game, model, player, tables)
    else:
        st.title("🏟️ 試合分析")
        no_data = game.empty and tables["appear"].empty
        st.info(f"{year}年の試合データがまだ登録されていません。" if no_data else pick_note)


st.set_page_config(page_title="TOYOTA BASEBALL", layout="wide", initial_sidebar_state="collapsed")
if st.session_state.get("ok"):
    main()
else:
    render_login()
