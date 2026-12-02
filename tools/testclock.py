"""テスト用: 時刻を日曜の昼 (12:00) に固定する. 予定 (寝ている時間・平日の外出など)・時間帯・曜日・時刻の条件・
行き先の営業時間が, テストを流す日時に左右されないように (本物の営業時間は places.open_state_real).
離れている相手からのメッセージの時刻の重み (presence.hour_factor) も昼のもの (本物は presence.hour_factor_real. 時刻の重みは tools/test_dawn.py で).
移動 (core/geo.py) には時間をかけない (すぐ着く. 移動そのものは tools/test_geo.py で).
株の市場は, いつでも開いていることにする (本物は market.is_open_real. 取引時間そのものは tools/test_market.py で).
気温は 20℃・屋外の行き先への気持ちは 1 にする (流す季節で結果が揺れないように. 本物は season.temp_real / out_factor_real. 気温そのものは tools/test_season.py で).
季節のつながり (行き先の向き不向き・冬の日の短さ・贈り物の季節) も効かせない (本物は season.place_ask_real など. tools/test_season_link.py で).
性格の値のキャラごとの揺れ (A60) も切る: 性格の値ちょうど (揺れそのものは tools/test_traitvar.py で).

    from testclock import fix_noon; fix_noon(engine)
"""
from datetime import datetime

NOON = datetime(2026, 10, 18, 12, 0)      # 日曜


def fix_noon(engine):
    App = engine.App
    if getattr(App, "_noon_fixed", False):
        return
    sched, ctx = App.scheduled_scene, App.context
    App.phase_at = lambda self, dt: {"id": "noon", "label": "昼", "pos": "", "neg": ""}
    App.scheduled_scene = lambda self, char, dt: sched(self, char, NOON)

    def context(self, char, st, dt, scene=None, **kw):
        c = ctx(self, char, st, dt, scene, **kw)
        c.update(hour=12, time=720, weekday=6, day="sun", weekend=True)
        return c
    App.context = context
    you = App.you_context

    def you_context(self, dt=None, roll=True):      # いまのあなた一人の条件 (一人で出かける・仕事に行く・研鑽など) も昼.
        c = you(self, dt, roll)                      # 時刻を指定したとき (約束の時刻のあなたの都合など) は, その時刻のまま
        if dt is None:
            c.update(hour=12, time=720, weekday=6, day="sun", weekend=True)
        return c
    App.you_context = you_context
    from core import geo, lifetype, market, nori, offline, places, presence
    lifetype.FIXED = "office"            # 新しく作る人の生活の型は会社員 (日曜の昼は家で手が空いている. 型そのものは tools/test_lifetype.py で)
    nori.hour_at_real = nori.hour_at                          # 会話のノリの時刻 (夜中は乗りにくい) も昼
    nori.hour_at = lambda now: NOON.hour
    geo.INSTANT = True
    presence.hour_factor_real = presence.hour_factor          # 離れている相手からのメッセージの時刻の重み (夜中はまず来ない)
    presence.hour_factor = lambda dt: presence.hour_factor_real(NOON)
    market.is_open_real = market.is_open
    market.is_open = lambda dt: True
    real = places.open_state
    places.open_state_real = real
    places.open_state = offline.open_state = lambda pid, dt: real(pid, NOON)
    from core import season
    season.temp_real, season.out_factor_real = season.temp, season.out_factor
    season.temp = lambda dt, wx=None: 20.0
    season.out_factor = lambda app, char, dt, wx=None: 1.0
    # 季節のつながり (S39) も流す季節で揺れないように: 行き先の向き不向き・冬の日の短さ・贈り物の季節. 本物は *_real (tools/test_season_link.py)
    for k, v in (("place_ask", lambda pid, dt: 1.0), ("place_fun", lambda pid, dt, rnd=None: 0.0),
                 ("winter_blue", lambda app, char, dt: 0.0), ("gift_season", lambda app, char, iid, dt, rnd=None: "")):
        setattr(season, k + "_real", getattr(season, k))
        setattr(season, k, v)
    season.day_range.cache_clear()
    from core import wardrobe        # 服の季節 (羽織る・試着の「いまの季節には合わない」) も NOON の秋. 12 月に流すとトレンチコートを断られていた
    wardrobe.Wardrobe.season_real = wardrobe.Wardrobe.season
    wardrobe.Wardrobe.season = staticmethod(lambda dt: season.season(NOON))
    App.FORGET_RATE_real, App.FORGET_RATE = App.FORGET_RATE, 0     # うっかり返し忘れはしない (返事が届くのを確かめるテストが揺れないように. 返し忘れは tools/test_hima.py)
    from core import traitvar
    traitvar.ON = False
    App._noon_fixed = True


def run_at(hour=11, minute=0, weekday=True):
    """時計 (time.time) を, 今日 (平日なら次の平日) の hour:minute から進むようにする (時刻表の電車・バスが走っている時間に.
    core/transit.py の経路は本物の時刻で探すので, 夜中に流すと始発待ちになる). datetime.now は変えない (fix_noon と使う)."""
    import time as _t
    from datetime import timedelta
    real = _t.time
    d = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    while weekday and d.weekday() >= 5:
        d += timedelta(days=1)
    off = d.timestamp() - real()
    _t.time = lambda: real() + off
    return d.timestamp()


def landed(app, r, cid=None):
    """向こうからのメッセージへの返事 (answer_approach) は, 相手の返しが時間差で届く (core/presence.py _reply).
    受け取り方を見るテスト用: 返事待ちを今すぐ届けたことにして, 届いた記録 {"entry": ...} を返す (返事待ちでなければ r のまま)."""
    import time as _t
    e = (r or {}).get("entry") or {}
    cid = cid or app.settings["active_character"]
    st = app.state(cid)
    pend = st.get("msg_pending") or {}
    if not e.get("sent") or pend.get("kind") != "ap_reply":
        return r
    st.pop("msg_pending", None)
    m = pend["meta"]
    e2 = app.presence.reply_land(app.char(cid), st, m["ap"], m["choice"], _t.time(), why=m.get("why"))
    app.save_state(cid)
    return {"entry": e2, "job": None}
