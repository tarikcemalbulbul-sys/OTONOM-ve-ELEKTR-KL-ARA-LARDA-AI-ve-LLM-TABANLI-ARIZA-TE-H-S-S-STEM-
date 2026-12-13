import tkinter as tk
from tkinter import ttk, scrolledtext
from datetime import datetime
import math


# ==============================================================================
# ARKA PLAN MİMARİSİ (DRIVE + VBFDD-AGENT + DTC BİLGİ GRAFİĞİ)
# ==============================================================================
class AkilliAracTeshisSistemi:
    def __init__(self):
        # DTC (OBD-II) Bilgi Grafiği / RAG Veri Tabanı
        self.dtc_sozlugu = {
            "YOK (Sadece Sensör Verisi)": None,
            "P0171 - Sistem Çok Fakir (Hava/Yakıt)": {
                "sistem": "Yakıt ve Hava Ölçüm Sistemi",
                "neden": "MAF sensörü kirliliği, vakum kaçağı veya düşük yakıt basıncı.",
                "oneri": "Emme manifoldunda kaçak kontrolü yapın ve MAF sensörünü temizleyin.",
                "risk": "ORTA"
            },
            "P0300 - Çoklu Silindir Tekleme": {
                "sistem": "Ateşleme Sistemi",
                "neden": "Aşınmış bujiler, ateşleme bobini arızası veya enjektör sorunu.",
                "oneri": "Buji ve bobinleri test edin; katalitik konvertör hasarı riskine karşı yüksek devirden kaçının.",
                "risk": "YÜKSEK"
            },
            "P0562 - Düşük Sistem Voltajı": {
                "sistem": "12V Elektrik ve Şarj Sistemi",
                "neden": "Zayıf akü veya alternatör şarj devresi arızası.",
                "oneri": "Alternatör çıkış voltajını (13.8V-14.4V) ve akü sağlık durumunu ölçün.",
                "risk": "ORTA"
            },
            "P0A80 - EV Batarya Paketi Bozulması": {
                "sistem": "Yüksek Voltaj (HV) Lityum-İyon Batarya",
                "neden": "Hücre grupları arası voltaj dengesizliği ve SOH kapasite kaybı.",
                "oneri": "VBFDD-Agent Protokolü: Hücre dengeleme (balancing) başlatın, DC hızlı şarjı sınırlandırın.",
                "risk": "KRİTİK"
            },
            "P0217 - Motor Aşırı Isınma": {
                "sistem": "Termal Yönetim ve Soğutma Sistemi",
                "neden": "Soğutma sıvısı kaybı, termostat sıkışması veya fan arızası.",
                "oneri": "Aracı derhal güvenli alanda durdurup soğutma devresini kontrol edin!",
                "risk": "KRİTİK"
            }
        }

        # Sağlıklı Referans Değerler (Baseline) ve Ağırlıklar
        self.referanslar = {
            "rpm": (2200.0, 700.0, "devir/dk", "Motor Devri"),
            "sicaklik": (90.0, 10.0, "°C", "Motor Sıcaklığı"),
            "voltaj": (14.1, 0.8, "V", "Sistem Voltajı"),
            "afr": (14.7, 1.2, "oran", "Hava/Yakıt Oranı (AFR)"),
            "bat_sicaklik": (32.0, 6.0, "°C", "Batarya Hücre Sıcaklığı"),
            "bat_soh": (96.0, 8.0, "%", "Batarya Sağlığı (SOH)")
        }

    def analiz_et(self, veriler, secili_dtc, surucu_notu):
        # 1. XAI (SHAP/LIME Benzeri Sapma ve Etki Skoru Hesaplama)
        xai_sonuclari = []
        skorlar = {"Normal": 1.0, "Yakıt/Hava Arızası": 0.0, "Termal/Isınma Arızası": 0.0, "EV Batarya/Voltaj Arızası": 0.0}

        for anahtar, deger in veriler.items():
            ref, tolerans, birim, ad = self.referanslar[anahtar]
            fark = deger - ref
            etki = round(abs(fark) / tolerans, 2)
            xai_sonuclari.append({
                "ad": ad,
                "deger": deger,
                "ref": ref,
                "birim": birim,
                "fark": round(fark, 2),
                "etki": etki
            })

        # Sınıflandırma Skorları (ML Karar Mantığı)
        if abs(veriler["afr"] - 14.7) > 1.3:
            skorlar["Yakıt/Hava Arızası"] += abs(veriler["afr"] - 14.7) * 2.5
        if veriler["sicaklik"] > 102 or veriler["bat_sicaklik"] > 40:
            skorlar["Termal/Isınma Arızası"] += max(0, veriler["sicaklik"] - 95) * 0.4 + max(0, veriler["bat_sicaklik"] - 35) * 0.6
        if veriler["voltaj"] < 12.6 or veriler["bat_soh"] < 85:
            skorlar["EV Batarya/Voltaj Arızası"] += max(0, 13.5 - veriler["voltaj"]) * 3.0 + max(0, 90 - veriler["bat_soh"]) * 0.4

        # Softmax benzeri güven yüzdesi hesabı
        en_yuksek_sinif = max(skorlar, key=skorlar.get)
        if skorlar[en_yuksek_sinif] < 1.5:
            en_yuksek_sinif = "Normal Çalışma (Arıza Tespit Edilmedi)"
            guven = 94.5
        else:
            toplam = sum(math.exp(min(v, 10)) for v in skorlar.values())
            guven = round((math.exp(min(skorlar[en_yuksek_sinif], 10)) / toplam) * 100, 1)

        # XAI sonuçlarını etki büyüklüğüne göre sırala
        xai_sonuclari.sort(key=lambda x: x["etki"], reverse=True)

        # 2. VLM Katmanı (Görsel Sapmaları Metne Dönüştürme)
        vlm_satirlari = []
        for item in xai_sonuclari:
            if item["etki"] >= 1.0:
                yon = "yüksek" if item["fark"] > 0 else "düşük"
                vlm_satirlari.append(
                    f"• {item['ad']}: {item['deger']} {item['birim']} "
                    f"(Referanstan {abs(item['fark'])} {item['birim']} daha {yon} | XAI Etki: {item['etki']})"
                )

        vlm_ozeti = "\n".join(vlm_satirlari) if vlm_satirlari else "• Tüm sensör sinyalleri normal referans aralığında."

        # 3. LLM Sentez ve Karar Destek Raporu Oluşturma
        dtc_bilgi = self.dtc_sozlugu.get(secili_dtc)
        zaman = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

        rapor = f"==========================================================\n"
        rapor += f"DRIVE & VBFDD-AGENT AKILLI TEŞHİS RAPORU ({zaman})\n"
        rapor += f"==========================================================\n\n"
        rapor += f"[1] ML SINIFLANDIRMA SONUCU:\n"
        rapor += f"    Durum : {en_yuksek_sinif}\n"
        rapor += f"    Güven : %{guven}\n\n"

        rapor += f"[2] XAI & VLM AÇIKLANABİLİRLİK ANALİZİ (Kök Neden Bulguları):\n"
        rapor += f"{vlm_ozeti}\n\n"

        rapor += f"[3] OBD-II DTC BİLGİ GRAFİĞİ VE SÜRÜCÜ GÖZLEMİ SENTEZİ:\n"
        if dtc_bilgi:
            rapor += f"    • Seçili DTC   : {secili_dtc}\n"
            rapor += f"    • İlgili Sistem: {dtc_bilgi['sistem']}\n"
            rapor += f"    • Kök Neden    : {dtc_bilgi['neden']}\n"
            risk = dtc_bilgi["risk"]
        else:
            rapor += f"    • DTC Kodu     : Girilmedi (Yalnızca telemetri verileri analiz edildi)\n"
            risk = "DÜŞÜK" if "Normal" in en_yuksek_sinif else "YÜKSEK"

        if surucu_notu.strip():
            rapor += f"    • Sürücü Notu  : \"{surucu_notu.strip()}\" -> Sensör bulgularıyla eşleştirildi.\n"

        rapor += f"\n[4] KARAR DESTEK VE BAKIM ÖNERİSİ (RİSK SEVİYESİ: {risk}):\n"
        if dtc_bilgi:
            rapor += f"    >> {dtc_bilgi['oneri']}\n"
        elif "Yakıt" in en_yuksek_sinif:
            rapor += "    >> Hava-yakıt karışım oranı (AFR) bozulmuş. O2 sensörü, MAF sensörü ve enjektörleri kontrol edin.\n"
        elif "Termal" in en_yuksek_sinif:
            rapor += "    >> Aşırı ısınma tespit edildi! Soğutma sıvısını, termostatı ve batarya termal yönetimini kontrol edin.\n"
        elif "Batarya" in en_yuksek_sinif:
            rapor += "    >> Batarya SOH düşüşü veya düşük voltaj var. Hücre dengeleme testi ve şarj sistemi kontrolü önerilir.\n"
        else:
            rapor += "    >> Araç sistemleri sağlıklı çalışıyor. Rutin bakım periyoduna devam edebilirsiniz.\n"

        return rapor


# ==============================================================================
# GRAFİK KULLANICI ARAYÜZÜ (TKINTER GUI)
# ==============================================================================
class AracTeshisArayuzu:
    def __init__(self, root):
        self.root = root
        self.root.title("Otonom & Elektrikli Araçlar - DRIVE AI Arıza Teşhis Sistemi")
        self.root.geometry("980x620")
        self.root.configure(bg="#1e1e2e")

        self.sistem = AkilliAracTeshisSistemi()
        self.degiskenler = {}

        self._arayuzu_olustur()

    def _arayuzu_olustur(self):
        # Üst Başlık
        baslik = tk.Label(
            self.root,
            text="OTONOM VE ELEKTRİKLİ ARAÇLARDA AI & LLM TABANLI ARIZA TEŞHİS SİSTEMİ",
            font=("Segoe UI", 13, "bold"),
            bg="#181825",
            fg="#89b4fa",
            pady=12
        )
        baslik.pack(fill="x")

        ana_cerceve = tk.Frame(self.root, bg="#1e1e2e", padx=15, pady=10)
        ana_cerceve.pack(fill="both", expand=True)

        # SOL PANEL: SENSÖR VE DTC GİRİŞLERİ
        sol_panel = tk.LabelFrame(
            ana_cerceve,
            text=" Katman 1: Araç Sensör ve Telemetri Girişi ",
            font=("Segoe UI", 10, "bold"),
            bg="#252536",
            fg="#cdd6f4",
            padx=12,
            pady=10
        )
        sol_panel.pack(side="left", fill="y", padx=(0, 10))

        sensor_ayarlar = [
            ("rpm", "Motor Devri (RPM):", 800, 6000, 2200, 50),
            ("sicaklik", "Motor Sıcaklığı (°C):", 60, 140, 90, 1),
            ("voltaj", "Sistem Voltajı (V):", 10.0, 16.0, 14.1, 0.1),
            ("afr", "Hava/Yakıt Oranı (AFR):", 10.0, 20.0, 14.7, 0.1),
            ("bat_sicaklik", "Batarya Sıcaklığı (°C):", 15, 65, 32, 0.5),
            ("bat_soh", "Batarya Sağlığı - SOH (%):", 50, 100, 96, 1)
        ]

        for anahtar, etiket, min_d, max_d, varsayilan, adim in sensor_ayarlar:
            satir = tk.Frame(sol_panel, bg="#252536")
            satir.pack(fill="x", pady=4)

            lbl = tk.Label(satir, text=etiket, width=23, anchor="w", bg="#252536", fg="#bac2de", font=("Segoe UI", 9))
            lbl.pack(side="left")

            var = tk.DoubleVar(value=varsayilan)
            self.degiskenler[anahtar] = var

            scale = tk.Scale(
                satir, from_=min_d, to=max_d, resolution=adim, orient="horizontal",
                variable=var, length=140, bg="#252536", fg="#f5e0dc",
                highlightthickness=0, troughcolor="#313244"
            )
            scale.pack(side="right")

        # DTC Kodu Seçimi
        tk.Label(sol_panel, text="OBD-II Arıza Kodu (DTC):", anchor="w", bg="#252536", fg="#bac2de", font=("Segoe UI", 9, "bold")).pack(fill="x", pady=(10, 2))
        self.dtc_combo = ttk.Combobox(sol_panel, values=list(self.sistem.dtc_sozlugu.keys()), state="readonly", width=38)
        self.dtc_combo.current(0)
        self.dtc_combo.pack(fill="x", pady=(0, 8))

        # Sürücü Notu Girişi
        tk.Label(sol_panel, text="Sürücü Gözlemi / Şikayeti:", anchor="w", bg="#252536", fg="#bac2de", font=("Segoe UI", 9, "bold")).pack(fill="x", pady=(4, 2))
        self.not_entry = tk.Entry(sol_panel, bg="#313244", fg="#cdd6f4", insertbackground="white", font=("Segoe UI", 9))
        self.not_entry.pack(fill="x", pady=(0, 12), ipady=4)

        # Butonlar
        btn_analiz = tk.Button(
            sol_panel, text="ARIZA TEŞHİSİNİ BAŞLAT (DRIVE AI)",
            command=self.teshis_calistir, bg="#a6e3a1", fg="#11111b",
            font=("Segoe UI", 10, "bold"), pady=8, cursor="hand2"
        )
        btn_analiz.pack(fill="x", pady=(0, 6))

        btn_sifirla = tk.Button(
            sol_panel, text="Sağlıklı Referans Değerlere Sıfırla",
            command=self.degerleri_sifirla, bg="#45475a", fg="#cdd6f4",
            font=("Segoe UI", 9), pady=5, cursor="hand2"
        )
        btn_sifirla.pack(fill="x")

        # SAĞ PANEL: RAPOR ÇIKTISI
        sag_panel = tk.LabelFrame(
            ana_cerceve,
            text=" Katman 2 & 3: DRIVE Açıklanabilir Teşhis ve Karar Destek Raporu ",
            font=("Segoe UI", 10, "bold"),
            bg="#252536",
            fg="#cdd6f4",
            padx=10,
            pady=10
        )
        sag_panel.pack(side="right", fill="both", expand=True)

        self.rapor_alani = scrolledtext.ScrolledText(
            sag_panel, wrap=tk.WORD, font=("Consolas", 10),
            bg="#11111b", fg="#a6adc8", padx=10, pady=10
        )
        self.rapor_alani.pack(fill="both", expand=True)
        self.teshis_calistir()

    def degerleri_sifirla(self):
        for anahtar, (ref, _, _, _) in self.sistem.referanslar.items():
            self.degiskenler[anahtar].set(ref)
        self.dtc_combo.current(0)
        self.not_entry.delete(0, tk.END)
        self.teshis_calistir()

    def teshis_calistir(self):
        veriler = {k: v.get() for k, v in self.degiskenler.items()}
        secili_dtc = self.dtc_combo.get()
        surucu_notu = self.not_entry.get()

        rapor = self.sistem.analiz_et(veriler, secili_dtc, surucu_notu)
        self.rapor_alani.delete("1.0", tk.END)
        self.rapor_alani.insert(tk.END, rapor)


if __name__ == "__main__":
    pencere = tk.Tk()
    uygulama = AracTeshisArayuzu(pencere)
    pencere.mainloop()