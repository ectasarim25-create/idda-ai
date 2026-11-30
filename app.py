import json
import math
from flask import Flask, request, jsonify, send_from_directory
from scripts.predict_matches import load_model_and_scaler, get_team_stats, predict_match
from scripts.collect_tff_data import collect_data, train_model
from tff_service import TFFService
import pandas as pd
import numpy as np
from pathlib import Path
import datetime as dt
import re
import sys
import unicodedata
import requests
from scipy.optimize import minimize
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import iddaa_excel as mackolik

app = Flask(__name__)

_LOGOS_DIR = Path(__file__).with_name("logos")
try:
    _LOGO_INDEX = json.loads((_LOGOS_DIR / "index.json").read_text(encoding="utf-8"))
except Exception:
    _LOGO_INDEX = {}


def _logo_key(name):
    x = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", x)


def _logo(name):
    if not name:
        return None
    keys = [_logo_key(name)]
    alias = _TAKIM_ALIAS.get(name)
    if alias:
        keys.append(_logo_key(alias))
    for key in keys:
        if key in _LOGO_INDEX:
            return _LOGO_INDEX[key]
    for key in keys:
        for k, v in _LOGO_INDEX.items():
            if len(key) >= 5 and (key in k or k in key):
                return v
    return None

# Model ve scaler'ı global olarak yükle
model, scaler = load_model_and_scaler()
if model is None or scaler is None:
    print("UYARI: Model yüklenemedi! Tahmin yapılamayacak.")

def _standings_from_local_csv():
    df = pd.read_csv(Path(__file__).parent / "matches_data.csv")
    df["_date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce")
    rows = []
    for _, m in df.iterrows():
        for side in ("home", "away"):
            rows.append({
                "team": m[f"{side}_team"],
                "points": int(m[f"{side}_points"]),
                "played": int(m[f"{side}_played"]),
                "won": int(m[f"{side}_won"]),
                "drawn": int(m[f"{side}_drawn"]),
                "lost": int(m[f"{side}_lost"]),
                "goals_for": int(m[f"{side}_goals_for"]),
                "goals_against": int(m[f"{side}_goals_against"]),
                "league_type": m["league_type"],
                "_date": m["_date"],
            })
    raw = pd.DataFrame(rows).sort_values("_date")
    # CSV'deki rakamlar mac basina degil, sezonun kumulatif toplami.
    # Bu yuzden her takim icin son kaydi (sezon sonu puan durumu) aliyoruz.
    out = raw.groupby(["team", "league_type"], as_index=False).tail(1).copy()
    out = out.sort_values("points", ascending=False).reset_index(drop=True)
    out["rank"] = out.index + 1
    return out[["team", "rank", "points", "played", "won", "drawn", "lost",
                "goals_for", "goals_against", "league_type"]]


def get_team_stats():
    """Puan durumu yerel CSV'den uretilir; harici API anahtari gerekmez."""
    return _standings_from_local_csv()

standings = get_team_stats()

def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


_TAKIM_ALIAS = {
    "A. Keçiörengüc": "Keçiörengücü",
    "Başakşehir Fk": "Istanbul Basaksehir",
    "Erzurumspor Fk": "Erzurum BB",
    "Esenler Erokspo": "Erokspor",
    "Iğdır Fk": "76 Iğdır Belediyespor",
}


def _map_team(name):
    n = _norm(name)
    if not n:
        return None
    for raw, target in _TAKIM_ALIAS.items():
        if _norm(raw) == n:
            return target
    names = [str(t) for t in standings["team"].tolist()]
    for t in names:
        if _norm(t) == n:
            return t
    for t in names:
        tn = _norm(t)
        if min(len(n), len(tn)) >= 5 and (n in tn or tn in n):
            return t
    return None


GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe",
          "Cuma", "Cumartesi", "Pazar"]


def _gun_etiket(d):
    return d.strftime("%d.%m.%Y") + " " + GUNLER[d.weekday()]


def _upcoming(limit=60, date_str=None):
    out = []
    session = requests.Session()
    try:
        session.get(mackolik.PAGE, headers={"User-Agent": mackolik.UA}, timeout=20)
    except Exception:
        pass
    today = dt.date.today()
    if date_str:
        gunler_list = [dt.datetime.strptime(date_str, "%d.%m.%Y").date()]
    else:
        gunler_list = [today, today + dt.timedelta(days=1)]
    gunler = [_gun_etiket(x) for x in gunler_list]
    for gun in gunler_list:
        date_str = gun.strftime("%d.%m.%Y")
        try:
            html = mackolik.get_html(session, date_str)
            rows = mackolik.parse_rows(html, date_str)
        except Exception as e:
            print("Mac cekme hatasi", date_str, e)
            continue
        for r in rows:
            parts = [x.strip() for x in str(r.get("Maç", "")).split(" - ")]
            if len(parts) < 2:
                continue
            out.append({
                "tarih": r.get("Tarih"), "saat": r.get("Saat"),
                "lig": r.get("Lig"), "mac": r.get("Maç"),
                "home": parts[0], "away": parts[1],
                "home_key": _map_team(parts[0]), "away_key": _map_team(parts[1]),
                "ms1": r.get("MS_1"), "msx": r.get("MS_X"), "ms2": r.get("MS_2"),
                "alt25": r.get("Alt_2.5"), "ust25": r.get("Üst_2.5"),
                "logo_home": _logo(parts[0]), "logo_away": _logo(parts[1]),
            })
        if len(out) >= limit:
            break
    return out[:limit], gunler


_MAXG = 10
_G = np.arange(_MAXG + 1)
_FACT = np.array([math.factorial(i) for i in _G])
_II, _JJ = np.indices((_MAXG + 1, _MAXG + 1))
_TOT = _II + _JJ
M_HOME, M_DRAW, M_AWAY = _II > _JJ, _II == _JJ, _II < _JJ
M_O15, M_O25, M_O35 = _TOT >= 2, _TOT >= 3, _TOT >= 4
M_BTTS = (_II >= 1) & (_JJ >= 1)


def _score_matrix(lh, la, rho=-0.10):
    ph = np.exp(-lh) * lh ** _G / _FACT
    pa = np.exp(-la) * la ** _G / _FACT
    m = np.outer(ph, pa)
    for i, j, sign in [(0, 0, -1), (0, 1, 1), (1, 0, 1), (1, 1, -1)]:
        m[i, j] *= 1 + rho * sign
    m = np.maximum(m, 1e-15)
    return m / m.sum()


def _fit_lambdas(p1, px, p2, p_over25=None):
    def loss(x):
        m = _score_matrix(float(np.exp(x[0])), float(np.exp(x[1])))
        err = ((m[M_HOME].sum() - p1) ** 2 +
               (m[M_DRAW].sum() - px) ** 2 +
               (m[M_AWAY].sum() - p2) ** 2)
        if p_over25 is not None:
            err += 4.0 * (m[M_O25].sum() - p_over25) ** 2
        return err
    best = None
    for start in [(0.3, 0.3), (0.7, 0.5), (0.5, 0.7), (1.0, 1.0)]:
        r = minimize(loss, np.log(start), method="Nelder-Mead",
                     options={"maxiter": 400, "xatol": 1e-6})
        if best is None or r.fun < best.fun:
            best = r
    return float(np.exp(best.x[0])), float(np.exp(best.x[1]))


@app.route('/logo/<path:name>')
def logo(name):
    return send_from_directory(_LOGOS_DIR, name)


@app.route('/api/piyasa', methods=['POST'])
def piyasa():
    """Oranlardan 1X2 + alt/ust + KG + skor tahmini uretir."""
    try:
        d = request.get_json() or {}
        odds = [float(d[k]) for k in ("ms1", "msx", "ms2")]
        if min(odds) <= 1.0:
            raise ValueError
    except Exception:
        return jsonify({"success": False, "error": "Gecersiz oran (ms1/msx/ms2 gerekli)"})

    raw = [1.0 / x for x in odds]
    total = sum(raw)
    p1, px, p2 = [x / total for x in raw]

    p_over25 = None
    try:
        u, a = float(d["ust25"]), float(d["alt25"])
        if u > 1.0 and a > 1.0:
            p_over25 = (1.0 / u) / (1.0 / u + 1.0 / a)
    except Exception:
        pass

    lh, la = _fit_lambdas(p1, px, p2, p_over25)
    m = _score_matrix(lh, la)
    flat = m.ravel()
    top = np.argsort(flat)[-5:][::-1]
    skorlar = [{"skor": f"{int(_G[i])}-{int(_G[j])}",
                "olasilik": round(float(flat[i * (_MAXG + 1) + j]) * 100, 1)}
               for i, j in [np.unravel_index(k, m.shape) for k in top]]

    return jsonify({
        "success": True,
        "olasiliklar": {"H": round(p1 * 100, 1), "D": round(px * 100, 1),
                        "A": round(p2 * 100, 1)},
        "adil_oranlar": [round(1.0 / x, 2) for x in (p1, px, p2)],
        "piyasa_marji_yuzde": round((total - 1) * 100, 1),
        "beklenen_gol": {"ev": round(lh, 2), "dep": round(la, 2),
                         "toplam": round(lh + la, 2)},
        "alt_ust": {
            "1.5": {"ust": round(float(m[M_O15].sum()) * 100, 1),
                    "alt": round((1 - m[M_O15].sum()) * 100, 1)},
            "2.5": {"ust": round(float(m[M_O25].sum()) * 100, 1),
                    "alt": round((1 - m[M_O25].sum()) * 100, 1)},
            "3.5": {"ust": round(float(m[M_O35].sum()) * 100, 1),
                    "alt": round((1 - m[M_O35].sum()) * 100, 1)},
        },
        "kg": {"var": round(float(m[M_BTTS].sum()) * 100, 1),
               "yok": round((1 - m[M_BTTS].sum()) * 100, 1)},
        "skorlar": skorlar,
        "not": "Alt/ust ve KG, 1X2 ve 2.5 oranlarina uyarlanmis Poisson/Dixon-Coles tahminidir.",
    })


@app.route('/gunun-maclari')
def gunun_maclari():
    try:
        gun = request.args.get("d")
        maclar, gunler = _upcoming(date_str=gun if gun else None)
        return jsonify({"success": True, "maclar": maclar, "gunler": gunler})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/teams', methods=['GET'])
def get_teams():
    try:
        # Tüm takımları al ve lig bilgisiyle birlikte döndür
        teams_data = []
        for _, team in standings.iterrows():
            teams_data.append({
                'name': team['team'],
                'league': 'Süper Lig' if team['league_type'] == 'super' else 'TFF 1. Lig'
            })
        return jsonify({'success': True, 'teams': teams_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/predict', methods=['POST'])
def predict():
    try:
        # Model kontrolü
        if model is None or scaler is None:
            return jsonify({
                'success': False,
                'error': 'Model yüklenemedi. Lütfen model eğitimini çalıştırın.'
            })
        
        data = request.get_json()
        
        if not data or 'home_team' not in data or 'away_team' not in data:
            return jsonify({
                'success': False,
                'error': 'Ev sahibi ve deplasman takımları gerekli'
            })
        
        home_team = data['home_team']
        away_team = data['away_team']
        
        if home_team not in standings['team'].values or away_team not in standings['team'].values:
            return jsonify({
                'success': False,
                'error': 'Geçersiz takım ismi'
            })
        
        # Detaylı istatistikleri hesapla
        from app.services.tff_service import TFFService
        tff_service = TFFService()
        
        # Maç verilerini al
        matches_super = tff_service.get_matches(2025, 'super')
        matches_tff1 = tff_service.get_matches(2025, 'tff1')
        all_matches = pd.concat([matches_super, matches_tff1], ignore_index=True)
        if all_matches.empty:
            all_matches = pd.read_csv(Path(__file__).parent / "matches_data.csv")
        
        # Detaylı istatistikleri hesapla
        detailed_stats = {}
        for team in [home_team, away_team]:
            detailed_stats[team] = tff_service.calculate_detailed_team_stats(team, all_matches)
        
        result = predict_match(model, scaler, standings, home_team, away_team, detailed_stats)
        
        try:
            # Sonuç başarılıysa ve prediction içinde skor_tahminleri varsa
            if result.get('success') and 'prediction' in result:
                prediction = result['prediction']
                
                # Olası skorları hesapla
                home_goals_avg = prediction['ev_sahibi_detay']['maç_başı_gol_ortalaması']
                away_goals_avg = prediction['deplasman_detay']['maç_başı_gol_ortalaması']
                home_conceded_avg = prediction['ev_sahibi_detay']['maç_başı_yenilen_gol_ortalaması']
                away_conceded_avg = prediction['deplasman_detay']['maç_başı_yenilen_gol_ortalaması']
                
                # Ev sahibi avantajı
                HOME_ADVANTAGE = 1.3
                home_goals_avg *= HOME_ADVANTAGE
                
                # Form etkisi (son maçlardaki galibiyet oranı)
                home_wins = int(prediction['ev_sahibi_form'].split(': ')[1].split(',')[0])
                away_wins = int(prediction['deplasman_form'].split(': ')[1].split(',')[0])
                home_form = home_wins / 5  # Son 5 maçtaki galibiyet oranı
                away_form = away_wins / 5
                
                # Form etkisini uygula
                home_goals_avg *= (0.8 + home_form * 0.4)  # Maksimum %40 etki
                away_goals_avg *= (0.8 + away_form * 0.4)
                
                # Savunma faktörünü hesaba kat
                defense_factor_home = away_conceded_avg / 1.5  # 1.5 ortalama lig gol sayısı
                defense_factor_away = home_conceded_avg / 1.5
                
                # Gol beklentilerini güncelle
                home_expected = home_goals_avg * defense_factor_away
                away_expected = away_goals_avg * defense_factor_home
                
                # Poisson dağılımı kullanarak skor olasılıklarını hesapla
                muhtemel_skorlar = []
                for home_goals in range(5):  # 0-4 gol arası
                    for away_goals in range(5):  # 0-4 gol arası
                        # Her bir takımın gol atma olasılığını hesapla
                        home_prob = np.exp(-home_expected) * (home_expected ** home_goals) / math.factorial(home_goals)
                        away_prob = np.exp(-away_expected) * (away_expected ** away_goals) / math.factorial(away_goals)
                        
                        # Toplam olasılığı hesapla
                        total_prob = home_prob * away_prob * 100
                        
                        # Mantıksız skorları filtrele
                        if abs(home_goals - away_goals) <= 3:  # 3'ten fazla fark olan skorları azalt
                            skor_mantikli = True
                        else:
                            skor_mantikli = False
                            total_prob *= 0.3  # Olasılığı %70 azalt
                        
                        # Beraberlik düzeltmesi
                        if home_goals == away_goals:
                            if abs(home_expected - away_expected) < 0.5:  # Takımlar dengeli ise
                                total_prob *= 1.2  # Beraberlik olasılığını %20 artır
                            else:
                                total_prob *= 0.8  # Beraberlik olasılığını %20 azalt
                        
                        muhtemel_skorlar.append({
                            'skor': f"{home_goals}-{away_goals}",
                            'oran': round(total_prob, 1),
                            'mantikli': skor_mantikli
                        })
                
                # Skorları olasılıklarına göre sırala
                muhtemel_skorlar.sort(key=lambda x: (x['mantikli'], x['oran']), reverse=True)
                
                # En olası 5 skoru al
                en_olasi_skorlar = muhtemel_skorlar[:5]
                
                # Oranları normalize et (toplam 100 olacak şekilde)
                toplam_oran = sum(skor['oran'] for skor in en_olasi_skorlar)
                for skor in en_olasi_skorlar:
                    skor['oran'] = round((skor['oran'] / toplam_oran) * 100)
                    del skor['mantikli']  # mantikli anahtarını kaldır
                
                # Son kontrol - toplamın tam 100 olmasını sağla
                toplam = sum(skor['oran'] for skor in en_olasi_skorlar)
                if toplam != 100:
                    # Farkı en yüksek olasılığa ekle
                    fark = 100 - toplam
                    en_olasi_skorlar[0]['oran'] += fark
                
                # Yanıt formatını düzenle
                response = {
                    'success': True,
                    'match': f"{home_team} vs {away_team}",
                    'prediction': {
                        'ev_sahibi_detay': prediction['ev_sahibi_detay'],
                        'deplasman_detay': prediction['deplasman_detay'],
                        'ev_sahibi_form': prediction['ev_sahibi_form'],
                        'deplasman_form': prediction['deplasman_form'],
                        'skor_tahminleri': en_olasi_skorlar,
                        'tahmin': prediction['tahmin'],
                        'olasiliklar': prediction['olasiliklar'],
                        'gol_sinirlari': prediction['gol_sinirlari'],
                        'ilk_yari_gol_analizi': prediction['ilk_yari_gol_analizi'],
                        'toplam_gol_analizi': prediction.get('toplam_gol_analizi', {}),
                        'ek_istatistikler': prediction['ek_istatistikler']
                    }
                }
                
                # Toplam gol analizi ekle
                if all(key in prediction for key in ['gol_sinirlari', 'ev_sahibi_detay', 'deplasman_detay']):
                    gol_sinirlari = prediction['gol_sinirlari']
                    ev_detay = prediction['ev_sahibi_detay']
                    dep_detay = prediction['deplasman_detay']
                    
                    # Gol aralıkları hesaplama
                    alt_15 = gol_sinirlari.get('1.5 Alt', 0)
                    alt_25 = gol_sinirlari.get('2.5 Alt', 0)
                    alt_35 = gol_sinirlari.get('3.5 Alt', 0)
                    
                    # Doğru gol aralığı olasılıklarını hesapla
                    gol_araliklari_ham = {
                        '0-1 Gol': alt_15,  # 0-1 gol olasılığı direkt 1.5 Alt
                        '2-3 Gol': alt_35 - alt_15,  # 2-3 gol olasılığı 3.5 Alt - 1.5 Alt
                        '4-5 Gol': 90 - alt_35,  # 4-5 gol olasılığı 3.5 Üst'ün çoğu
                        '6+ Gol': 10  # 6+ gol için sabit düşük bir olasılık
                    }
                    
                    # Toplam oranı hesapla
                    toplam_oran = sum(gol_araliklari_ham.values())
                    
                    # Oranları normalize et (%100'e tamamla)
                    gol_araliklari_normalize = {
                        aralik: round((oran / toplam_oran) * 100) 
                        for aralik, oran in gol_araliklari_ham.items()
                    }
                    
                    # Son kontrol - toplamın tam 100 olmasını sağla
                    toplam = sum(gol_araliklari_normalize.values())
                    if toplam != 100:
                        # Farkı en yüksek olasılığa ekle veya çıkar
                        en_yuksek_aralik = max(gol_araliklari_normalize.items(), key=lambda x: x[1])[0]
                        gol_araliklari_normalize[en_yuksek_aralik] += (100 - toplam)
                    
                    # Takım detayları
                    ev_gol_ort = ev_detay.get('maç_başı_gol_ortalaması', 0)
                    ev_yenilen_ort = ev_detay.get('maç_başı_yenilen_gol_ortalaması', 0)
                    dep_gol_ort = dep_detay.get('maç_başı_gol_ortalaması', 0)
                    dep_yenilen_ort = dep_detay.get('maç_başı_yenilen_gol_ortalaması', 0)
                    
                    response['prediction']['toplam_gol_analizi'] = {
                        'beklenen_gol_araligi': {
                            aralik: {
                                'oran': oran,
                                'analiz': {
                                    '0-1 Gol': 'Düşük skorlu maç beklentisi',
                                    '2-3 Gol': 'Orta skorlu maç beklentisi',
                                    '4-5 Gol': 'Yüksek skorlu maç beklentisi',
                                    '6+ Gol': 'Çok yüksek skorlu maç beklentisi'
                                }[aralik]
                            }
                            for aralik, oran in gol_araliklari_normalize.items()
                        },
                        'takim_analizi': {
                            'ev_sahibi': {
                                'mac_basi_gol': ev_gol_ort,
                                'mac_basi_yenilen': ev_yenilen_ort,
                                'toplam_gol_etkisi': round((ev_gol_ort + ev_yenilen_ort) / 2, 2)
                            },
                            'deplasman': {
                                'mac_basi_gol': dep_gol_ort,
                                'mac_basi_yenilen': dep_yenilen_ort,
                                'toplam_gol_etkisi': round((dep_gol_ort + dep_yenilen_ort) / 2, 2)
                            }
                        },
                        'genel_analiz': {
                            'toplam_gol_egilimi': round((ev_gol_ort + ev_yenilen_ort + dep_gol_ort + dep_yenilen_ort) / 4, 2),
                            'yuksek_skor_olasiligi': gol_sinirlari.get('2.5 Üst', 0),
                            'dusuk_skor_olasiligi': gol_sinirlari.get('2.5 Alt', 0)
                        }
                    }
                    
                    # En olası gol aralığını hesapla
                    gol_araliklari = response['prediction']['toplam_gol_analizi']['beklenen_gol_araligi']
                    en_olasi_aralik = max(gol_araliklari.items(), key=lambda x: x[1]['oran'])[0]
                    response['prediction']['toplam_gol_analizi']['en_olasilik_gol_araligi'] = en_olasi_aralik
                
                return jsonify(response)
            
            return jsonify(result)
            
        except Exception as e:
            print(f"Yanıt formatı düzenleme hatası: {str(e)}")
            return jsonify(result)
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/model/train/tr', methods=['GET'])
def train_turkish_model():
    try:
        global model, scaler, standings
        print("\nTürk takımları için model eğitimi başlıyor...")
        
        # Veri toplama
        print("\nVeri toplama aşaması başladı...")
        matches = collect_data()
        
        if matches.empty:
            return jsonify({
                'success': False,
                'error': 'Veri toplanamadı'
            })
        
        # Model eğitimi
        print("\nModel eğitimi aşaması başladı...")
        model, scaler = train_model(matches)
        
        # Güncel takım istatistiklerini güncelle
        standings = get_team_stats()
        
        return jsonify({
            'success': True,
            'message': 'Model başarıyla eğitildi ve güncellendi',
            'total_matches': len(matches)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Model eğitimi sırasında hata oluştu: {str(e)}'
        })

@app.route('/')
def index():
    """Cam efektli, animasyonlu piyasa analiz arayuzu."""
    page = Path(__file__).with_name("demo_design.html")
    return page.read_text(encoding="utf-8")


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)
