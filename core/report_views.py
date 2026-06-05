from datetime import datetime, time
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .views import giris_gerekli, rol_gerekli, ortak_context
from .firestore_service import (
    teslimleri_listele,
    odevleri_listele,
    siniflari_listele,
    dersleri_listele,
    kullanicilari_listele,
)


BASE_DIR = Path(__file__).resolve().parent.parent


def reportlab_font_yolu(dosya_adi):
    for klasor in rl_config.TTFSearchPath:
        font_yolu = Path(klasor) / dosya_adi
        if font_yolu.exists():
            return font_yolu

    return None


def turkce_font_ayarla():
    normal_font = "Helvetica"
    bold_font = "Helvetica-Bold"

    font_adaylari = [
        {
            "normal": reportlab_font_yolu("Vera.ttf"),
            "bold": reportlab_font_yolu("VeraBd.ttf"),
        },
        {
            "normal": Path("C:/Windows/Fonts/arial.ttf"),
            "bold": Path("C:/Windows/Fonts/arialbd.ttf"),
        },
        {
            "normal": Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            "bold": Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        },
        {
            "normal": BASE_DIR / "static" / "fonts" / "DejaVuSans.ttf",
            "bold": BASE_DIR / "static" / "fonts" / "DejaVuSans-Bold.ttf",
        },
    ]

    for aday in font_adaylari:
        try:
            normal_yol = aday.get("normal")
            bold_yol = aday.get("bold")

            if normal_yol and normal_yol.exists():
                pdfmetrics.registerFont(TTFont("TurkceNormal", str(normal_yol)))
                normal_font = "TurkceNormal"

                if bold_yol and bold_yol.exists():
                    pdfmetrics.registerFont(TTFont("TurkceBold", str(bold_yol)))
                    bold_font = "TurkceBold"
                else:
                    bold_font = "TurkceNormal"

                break
        except Exception:
            normal_font = "Helvetica"
            bold_font = "Helvetica-Bold"

    return normal_font, bold_font


def pdf_paragraf(deger, style):
    metin = str(deger if deger is not None else "-")
    return Paragraph(escape(metin), style)


def tarih_parse_et(value):
    if not value:
        return None

    if isinstance(value, datetime):
        return value

    text = str(value).strip()

    try:
        if text.endswith("Z"):
            text = text.replace("Z", "+00:00")

        parsed = datetime.fromisoformat(text)

        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, timezone.get_current_timezone())

        return parsed
    except Exception:
        pass

    for fmt in ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"]:
        try:
            parsed = datetime.strptime(text, fmt)

            if timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed, timezone.get_current_timezone())

            return parsed
        except Exception:
            continue

    return None


def form_tarihi_parse_et(value, gun_sonu=False):
    if not value:
        return None

    try:
        parsed_date = datetime.strptime(value, "%Y-%m-%d").date()

        if gun_sonu:
            parsed_datetime = datetime.combine(parsed_date, time.max)
        else:
            parsed_datetime = datetime.combine(parsed_date, time.min)

        return timezone.make_aware(parsed_datetime, timezone.get_current_timezone())
    except Exception:
        return None


def tr_tarih_yaz(value):
    parsed = tarih_parse_et(value)

    if not parsed:
        return "-"

    return timezone.localtime(parsed).strftime("%d.%m.%Y %H:%M")


def filtreli_teslimleri_getir(request):
    sinif_id = request.GET.get("sinif_id", "").strip()
    ders_id = request.GET.get("ders_id", "").strip()
    durum = request.GET.get("durum", "").strip()
    arama = request.GET.get("arama", "").strip().lower()

    baslangic_tarihi = request.GET.get("baslangic_tarihi", "").strip()
    bitis_tarihi = request.GET.get("bitis_tarihi", "").strip()
    siralama = request.GET.get("siralama", "yeni").strip()

    baslangic_dt = form_tarihi_parse_et(baslangic_tarihi, gun_sonu=False)
    bitis_dt = form_tarihi_parse_et(bitis_tarihi, gun_sonu=True)

    teslimler = teslimleri_listele()

    if sinif_id:
        teslimler = [t for t in teslimler if t.get("sinif_id") == sinif_id]

    if ders_id:
        teslimler = [t for t in teslimler if t.get("ders_id") == ders_id]

    if durum:
        teslimler = [t for t in teslimler if t.get("durum") == durum]

    if baslangic_dt:
        teslimler = [
            t for t in teslimler
            if tarih_parse_et(t.get("teslim_tarihi") or t.get("created_at")) and tarih_parse_et(t.get("teslim_tarihi") or t.get("created_at")) >= baslangic_dt
        ]

    if bitis_dt:
        teslimler = [
            t for t in teslimler
            if tarih_parse_et(t.get("teslim_tarihi") or t.get("created_at")) and tarih_parse_et(t.get("teslim_tarihi") or t.get("created_at")) <= bitis_dt
        ]

    if arama:
        aranacak_alanlar = [
            "ogrenci_ad",
            "ogrenci_no",
            "sinif_ad",
            "ders_ad",
            "odev_baslik",
            "ogretmen_ad",
            "durum",
            "ogretmen_notu",
        ]

        sonuc = []

        for teslim in teslimler:
            for alan in aranacak_alanlar:
                deger = str(teslim.get(alan, "")).lower()
                if arama in deger:
                    sonuc.append(teslim)
                    break

        teslimler = sonuc

    def siralama_tarihi(teslim):
        parsed = tarih_parse_et(teslim.get("teslim_tarihi") or teslim.get("created_at"))
        return parsed or datetime.min.replace(tzinfo=timezone.get_current_timezone())

    if siralama == "eski":
        teslimler = sorted(teslimler, key=siralama_tarihi)
    else:
        teslimler = sorted(teslimler, key=siralama_tarihi, reverse=True)
        siralama = "yeni"

    return {
        "teslimler": teslimler,
        "sinif_id": sinif_id,
        "ders_id": ders_id,
        "durum": durum,
        "arama": request.GET.get("arama", "").strip(),
        "baslangic_tarihi": baslangic_tarihi,
        "bitis_tarihi": bitis_tarihi,
        "siralama": siralama,
    }


def durum_say(teslimler, durum):
    return len([t for t in teslimler if t.get("durum") == durum])


def puan_yaz(teslim):
    puan = teslim.get("puan")

    if puan is None or puan == "":
        return "Not yok"

    return f"{puan}/100"


def durum_yaz(durum):
    durumlar = {
        "TESLIM_EDILDI": "Teslim Edildi",
        "GEC_TESLIM": "Geç Teslim",
        "KONTROL_EDILDI": "Kontrol Edildi",
        "REDDEDILDI": "Reddedildi",
    }

    return durumlar.get(durum, durum or "-")


@giris_gerekli
@rol_gerekli("ADMIN")
def raporlar(request):
    filtre = filtreli_teslimleri_getir(request)
    teslimler = filtre["teslimler"]

    kullanicilar = kullanicilari_listele()
    ogrenciler = [u for u in kullanicilar if u.get("rol") == "OGRENCI"]
    ogretmenler = [u for u in kullanicilar if u.get("rol") == "OGRETMEN"]

    for teslim in teslimler:
        teslim["teslim_tarihi_tr"] = tr_tarih_yaz(teslim.get("teslim_tarihi") or teslim.get("created_at"))

    context = ortak_context(request)
    context.update({
        "siniflar": siniflari_listele(sadece_aktif=True),
        "dersler": dersleri_listele(sadece_aktif=True),
        "teslimler": teslimler,

        "sinif_id": filtre["sinif_id"],
        "ders_id": filtre["ders_id"],
        "durum": filtre["durum"],
        "arama": filtre["arama"],
        "baslangic_tarihi": filtre["baslangic_tarihi"],
        "bitis_tarihi": filtre["bitis_tarihi"],
        "siralama": filtre["siralama"],

        "toplam_odev": len(odevleri_listele()),
        "toplam_teslim": len(teslimler),
        "teslim_edildi": durum_say(teslimler, "TESLIM_EDILDI"),
        "gec_teslim": durum_say(teslimler, "GEC_TESLIM"),
        "kontrol_edildi": durum_say(teslimler, "KONTROL_EDILDI"),
        "reddedildi": durum_say(teslimler, "REDDEDILDI"),
        "toplam_ogrenci": len(ogrenciler),
        "toplam_ogretmen": len(ogretmenler),
    })

    return render(request, "reports/index.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def rapor_pdf(request):
    filtre = filtreli_teslimleri_getir(request)
    teslimler = filtre["teslimler"]

    normal_font, bold_font = turkce_font_ayarla()

    buffer = BytesIO()
    dosya_adi = f"odev_teslim_raporu_{timezone.now().strftime('%Y%m%d_%H%M')}.pdf"

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{dosya_adi}"'

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=22,
        leftMargin=22,
        topMargin=22,
        bottomMargin=22,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "RaporBaslik",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#2E1065"),
        alignment=1,
    )

    normal_style = ParagraphStyle(
        "RaporNormal",
        parent=styles["Normal"],
        fontName=normal_font,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#111827"),
    )

    header_cell_style = ParagraphStyle(
        "RaporTabloBaslik",
        parent=styles["Normal"],
        fontName=bold_font,
        fontSize=7,
        leading=9,
        textColor=colors.white,
    )

    table_cell_style = ParagraphStyle(
        "RaporTabloHucre",
        parent=styles["Normal"],
        fontName=normal_font,
        fontSize=6.5,
        leading=8,
        textColor=colors.HexColor("#111827"),
    )

    elements = []

    elements.append(Paragraph("Okul Yönetim Sistemi - Ödev Teslim Raporu", title_style))
    elements.append(Spacer(1, 8))

    tarih = timezone.localtime(timezone.now()).strftime("%d.%m.%Y %H:%M")
    elements.append(Paragraph(f"Oluşturma Tarihi: {tarih}", normal_style))
    elements.append(Paragraph(f"Toplam Teslim: {len(teslimler)}", normal_style))

    filtre_bilgisi = []

    if filtre["sinif_id"]:
        filtre_bilgisi.append("Sınıf filtresi uygulandı")

    if filtre["ders_id"]:
        filtre_bilgisi.append("Ders filtresi uygulandı")

    if filtre["durum"]:
        filtre_bilgisi.append(f"Durum: {durum_yaz(filtre['durum'])}")

    if filtre["arama"]:
        filtre_bilgisi.append(f"Arama: {filtre['arama']}")

    if filtre["baslangic_tarihi"]:
        filtre_bilgisi.append(f"Başlangıç Tarihi: {filtre['baslangic_tarihi']}")

    if filtre["bitis_tarihi"]:
        filtre_bilgisi.append(f"Bitiş Tarihi: {filtre['bitis_tarihi']}")

    if filtre["siralama"] == "eski":
        filtre_bilgisi.append("Sıralama: Eskiden yeniye")
    else:
        filtre_bilgisi.append("Sıralama: Yeniden eskiye")

    if filtre_bilgisi:
        elements.append(Paragraph("Filtreler: " + " / ".join(filtre_bilgisi), normal_style))

    elements.append(Spacer(1, 12))

    data = [
        [
            pdf_paragraf("Öğrenci", header_cell_style),
            pdf_paragraf("Okul No", header_cell_style),
            pdf_paragraf("Sınıf", header_cell_style),
            pdf_paragraf("Ders", header_cell_style),
            pdf_paragraf("Ödev", header_cell_style),
            pdf_paragraf("Öğretmen", header_cell_style),
            pdf_paragraf("Teslim Tarihi", header_cell_style),
            pdf_paragraf("Durum", header_cell_style),
            pdf_paragraf("Puan", header_cell_style),
            pdf_paragraf("Öğretmen Notu", header_cell_style),
        ]
    ]

    for teslim in teslimler:
        data.append([
            pdf_paragraf(teslim.get("ogrenci_ad", "-"), table_cell_style),
            pdf_paragraf(teslim.get("ogrenci_no", "-"), table_cell_style),
            pdf_paragraf(teslim.get("sinif_ad", "-"), table_cell_style),
            pdf_paragraf(teslim.get("ders_ad", "-"), table_cell_style),
            pdf_paragraf(teslim.get("odev_baslik", "-"), table_cell_style),
            pdf_paragraf(teslim.get("ogretmen_ad", "-"), table_cell_style),
            pdf_paragraf(tr_tarih_yaz(teslim.get("teslim_tarihi") or teslim.get("created_at")), table_cell_style),
            pdf_paragraf(durum_yaz(teslim.get("durum", "")), table_cell_style),
            pdf_paragraf(puan_yaz(teslim), table_cell_style),
            pdf_paragraf(teslim.get("ogretmen_notu", "-") or "-", table_cell_style),
        ])

    if len(data) == 1:
        data.append([
            pdf_paragraf("Kayıt yok", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
            pdf_paragraf("-", table_cell_style),
        ])

    table = Table(
        data,
        repeatRows=1,
        colWidths=[78, 48, 42, 60, 105, 76, 92, 68, 48, 110],
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4C1D95")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("FONTSIZE", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),

        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F5F3FF")),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#111827")),
        ("FONTNAME", (0, 1), (-1, -1), normal_font),
        ("FONTSIZE", (0, 1), (-1, -1), 6.5),
        ("LEADING", (0, 1), (-1, -1), 8),

        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DDD6FE")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.HexColor("#FFFFFF"),
            colors.HexColor("#F5F3FF"),
        ]),
    ]))

    elements.append(table)

    doc.build(elements)

    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)

    return response
