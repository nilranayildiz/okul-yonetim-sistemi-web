import base64
from functools import wraps

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from .firebase_auth_helpers import (
    sifre_dogrula,
    veli_giris_numarasi_uret,
)
from .firestore_service import (
    alan_ile_getir,
    belge_getir,
    belge_sil,
    kullanici_giris_numarasina_gore_getir,
    kullanici_olustur,
    kullanici_guncelle,
    kullanici_sifre_degistir,
    kullanicilari_listele,
    aktif_sifre_talebi_kodla_getir,
    sifre_talebi_getir,
    sifre_talebi_kullan,
    sifre_talebi_olustur,
    sifre_talebi_onayla,
    sifre_talebi_reddet,
    sifre_talepleri_listele,
    sinif_olustur,
    siniflari_listele,
    sinif_getir,
    sinif_guncelle,
    sinif_sil as fs_sinif_sil,
    ders_olustur,
    dersleri_listele,
    ders_getir,
    ders_guncelle,
    ders_sil as fs_ders_sil,
    ders_atamasi_olustur,
    ders_atamalarini_listele,
    ders_atamasi_getir,
    ders_atamasi_guncelle,
    ders_atamasi_sil as fs_ders_atamasi_sil,
    odev_olustur,
    odevleri_listele,
    odev_getir,
    odev_guncelle,
    odev_sil as fs_odev_sil,
    teslim_olustur,
    teslimleri_listele,
    teslim_getir,
    teslim_guncelle,
    teslim_sil as fs_teslim_sil,
    proje_sifirlama_onizleme,
    proje_verilerini_sifirla,
)


# =========================================================
# OTURUM / YETKİ
# =========================================================

def aktif_kullanici_al(request):
    user_id = request.session.get("firebase_user_id")

    if not user_id:
        return None

    return belge_getir("users", user_id)


def aktif_rol_al(request):
    kullanici = aktif_kullanici_al(request)

    if not kullanici:
        return None

    return kullanici.get("rol")


def giris_gerekli(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not aktif_kullanici_al(request):
            messages.error(request, "Bu sayfaya erişmek için giriş yapmalısınız.")
            return redirect("giris")
        return view_func(request, *args, **kwargs)
    return never_cache(wrapper)


def rol_gerekli(*izinli_roller):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            kullanici = aktif_kullanici_al(request)

            if not kullanici:
                messages.error(request, "Bu sayfaya erişmek için giriş yapmalısınız.")
                return redirect("giris")

            if kullanici.get("rol") not in izinli_roller:
                messages.error(request, "Bu işlem için yetkiniz yok.")
                return redirect("panel")

            return view_func(request, *args, **kwargs)
        return never_cache(wrapper)
    return decorator


def ortak_context(request):
    kullanici = aktif_kullanici_al(request)
    return {
        "aktif_kullanici": kullanici,
        "rol": kullanici.get("rol") if kullanici else None,
    }


def giris_sonrasi_yonlendir(kullanici):
    rol = kullanici.get("rol")

    if rol == "ADMIN":
        return "panel"
    if rol == "OGRETMEN":
        return "ogretmen_paneli"
    if rol == "OGRENCI":
        return "ogrenci_paneli"
    if rol == "VELI":
        return "veli_paneli"

    return "giris"


def rol_adi_normalize(rol):
    rol_haritasi = {
        "admin": "ADMIN",
        "ogretmen": "OGRETMEN",
        "ogrenci": "OGRENCI",
        "veli": "VELI",
        "ADMIN": "ADMIN",
        "OGRETMEN": "OGRETMEN",
        "OGRENCI": "OGRENCI",
        "VELI": "VELI",
    }

    return rol_haritasi.get((rol or "").strip())


def filtrele_arama(liste, arama, alanlar):
    arama = (arama or "").lower().strip()

    if not arama:
        return liste

    sonuc = []

    for item in liste:
        for alan in alanlar:
            deger = str(item.get(alan, "")).lower()
            if arama in deger:
                sonuc.append(item)
                break

    return sonuc


def sinif_kapasitesi_al(request):
    try:
        kapasite = int(request.POST.get("kapasite", "30") or 30)
    except ValueError:
        kapasite = 30

    return max(1, min(kapasite, 50))


def gorsel_data_url_al(request, alan_adi):
    dosya = request.FILES.get(alan_adi)

    if not dosya:
        return None

    if not dosya.content_type.startswith("image/"):
        raise ValueError("Yalnızca görsel dosyası seçebilirsiniz.")

    if dosya.size > 600 * 1024:
        raise ValueError("Görsel boyutu en fazla 600 KB olmalıdır.")

    encoded = base64.b64encode(dosya.read()).decode("ascii")
    return f"data:{dosya.content_type};base64,{encoded}"


# =========================================================
# GİRİŞ / ÇIKIŞ
# =========================================================

def giris(request):
    if aktif_kullanici_al(request):
        return redirect(giris_sonrasi_yonlendir(aktif_kullanici_al(request)))

    if request.method == "POST":
        giris_numarasi = request.POST.get("kullanici_adi", "").strip()
        sifre = request.POST.get("sifre", "").strip()
        secili_rol = rol_adi_normalize(request.POST.get("kullanici_rolu", ""))

        if not giris_numarasi or not sifre:
            messages.error(request, "Lütfen giriş numarası ve şifre girin.")
            return redirect("giris")

        if secili_rol not in ["ADMIN", "OGRETMEN", "OGRENCI", "VELI"]:
            messages.error(request, "Lütfen giriş rolünüzü seçin.")
            return redirect("giris")

        kullanici = kullanici_giris_numarasina_gore_getir(giris_numarasi)

        if not kullanici:
            messages.error(request, "Giriş numarası veya şifre hatalı.")
            return redirect("giris")

        if kullanici.get("rol") != secili_rol:
            messages.error(request, "Seçilen rol ile giriş numarası eşleşmiyor.")
            return redirect("giris")

        if not kullanici.get("aktif_mi", True):
            messages.error(request, "Bu kullanıcı pasif durumda.")
            return redirect("giris")

        if not sifre_dogrula(sifre, kullanici.get("sifre_hash")):
            talep = aktif_sifre_talebi_kodla_getir(kullanici["id"], sifre)

            if talep:
                request.session["sifre_yenileme_talep_id"] = talep["id"]
                request.session["sifre_yenileme_user_id"] = kullanici["id"]
                request.session.modified = True
                return redirect("yeni_sifre_olustur")

            messages.error(request, "Giriş numarası veya şifre hatalı.")
            return redirect("giris")

        request.session["firebase_user_id"] = kullanici["id"]
        request.session["firebase_user_role"] = kullanici.get("rol")
        request.session.modified = True

        messages.success(request, "Giriş başarılı.")
        return redirect(giris_sonrasi_yonlendir(kullanici))

    return render(request, "auth/login.html")


@never_cache
def cikis(request):
    request.session.flush()
    messages.success(request, "Oturum kapatıldı.")
    return redirect("giris")


@rol_gerekli("ADMIN")
def gizli_site_reset(request):
    onizleme = proje_sifirlama_onizleme()
    silinenler = None

    if request.method == "POST":
        onay = request.POST.get("onay", "").strip()
        admin_numara = request.POST.get("admin_numara", "").strip()
        admin_sifre = request.POST.get("admin_sifre", "").strip()

        if onay != "SIFIRLA":
            messages.error(request, "Sifirlama icin kutuya tam olarak SIFIRLA yazmalisiniz.")
            return redirect("gizli_site_reset")

        if not admin_numara or not admin_sifre:
            messages.error(request, "Yeni admin numarasi ve sifresi zorunludur.")
            return redirect("gizli_site_reset")

        if len(admin_sifre) < 6:
            messages.error(request, "Yeni admin sifresi en az 6 karakter olmalidir.")
            return redirect("gizli_site_reset")

        silinenler = proje_verilerini_sifirla()
        yeni_admin = kullanici_olustur(
            rol="ADMIN",
            ad_soyad="Sistem Yoneticisi",
            giris_numarasi=admin_numara,
            sifre=admin_sifre,
            aktif_mi=True,
        )
        request.session.flush()

    return render(
        request,
        "admin_tools/site_reset.html",
        {
            "onizleme": onizleme,
            "silinenler": silinenler,
            "yeni_admin": yeni_admin if silinenler else None,
        },
    )


def sifremi_unuttum(request):
    if aktif_kullanici_al(request):
        return redirect(giris_sonrasi_yonlendir(aktif_kullanici_al(request)))

    if request.method == "POST":
        rol = rol_adi_normalize(request.POST.get("rol", ""))
        ad_soyad = " ".join(request.POST.get("ad_soyad", "").strip().split())
        giris_numarasi = request.POST.get("giris_numarasi", "").strip()

        if rol not in ["OGRETMEN", "OGRENCI", "VELI"]:
            messages.error(request, "Lütfen öğrenci, veli veya öğretmen rolünü seçin.")
            return redirect("sifremi_unuttum")

        if not ad_soyad or not giris_numarasi:
            messages.error(request, "Ad soyad ve numara alanları zorunludur.")
            return redirect("sifremi_unuttum")

        kullanici = kullanici_giris_numarasina_gore_getir(giris_numarasi)

        ad_eslesiyor = kullanici and kullanici.get("ad_soyad", "").strip().lower() == ad_soyad.lower()

        if not kullanici or kullanici.get("rol") != rol or not ad_eslesiyor:
            messages.error(request, "Bu bilgilerle eşleşen kullanıcı bulunamadı. Ad soyad, numara ve rol aynı kişiye ait olmalıdır.")
            return redirect("sifremi_unuttum")

        if not kullanici.get("aktif_mi", True):
            messages.error(request, "Bu kullanıcı pasif durumda olduğu için şifre talebi gönderilemez.")
            return redirect("sifremi_unuttum")

        try:
            sifre_talebi_olustur(kullanici)
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("sifremi_unuttum")

        messages.success(request, "Şifre talebiniz yönetici paneline gönderildi.")
        return redirect("giris")

    return render(request, "auth/forgot_password.html")


def yeni_sifre_olustur(request):
    talep_id = request.session.get("sifre_yenileme_talep_id")
    user_id = request.session.get("sifre_yenileme_user_id")
    talep = sifre_talebi_getir(talep_id) if talep_id else None

    if not talep or talep.get("user_id") != user_id or talep.get("durum") != "ONAYLANDI":
        messages.error(request, "Şifre yenileme bağlantısı geçersiz veya süresi dolmuş.")
        return redirect("giris")

    if request.method == "POST":
        yeni_sifre = request.POST.get("yeni_sifre", "").strip()
        yeni_sifre_tekrar = request.POST.get("yeni_sifre_tekrar", "").strip()

        if not yeni_sifre or not yeni_sifre_tekrar:
            messages.error(request, "Yeni şifre alanlarını doldurun.")
            return redirect("yeni_sifre_olustur")

        if yeni_sifre != yeni_sifre_tekrar:
            messages.error(request, "Girilen şifreler aynı değil.")
            return redirect("yeni_sifre_olustur")

        if len(yeni_sifre) < 6:
            messages.error(request, "Şifre en az 6 karakter olmalıdır.")
            return redirect("yeni_sifre_olustur")

        kullanici_sifre_degistir(user_id, yeni_sifre)
        sifre_talebi_kullan(talep_id)
        request.session.pop("sifre_yenileme_talep_id", None)
        request.session.pop("sifre_yenileme_user_id", None)
        request.session.modified = True

        messages.success(request, "Şifreniz güncellendi. Yeni şifrenizle giriş yapabilirsiniz.")
        return redirect("giris")

    return render(request, "auth/new_password.html", {"talep": talep})


# =========================================================
# PANEL
# =========================================================

@giris_gerekli
def panel(request):
    kullanici = aktif_kullanici_al(request)

    if kullanici.get("rol") == "OGRETMEN":
        return redirect("ogretmen_paneli")
    if kullanici.get("rol") == "OGRENCI":
        return redirect("ogrenci_paneli")
    if kullanici.get("rol") == "VELI":
        return redirect("veli_paneli")

    kullanicilar = kullanicilari_listele()
    siniflar_l = siniflari_listele()
    dersler_l = dersleri_listele()
    atamalar = ders_atamalarini_listele()
    odevler_l = odevleri_listele()
    teslimler_l = teslimleri_listele()

    context = ortak_context(request)
    context.update({
        "toplam_sinif": len(siniflar_l),
        "toplam_ders": len(dersler_l),
        "toplam_ogretmen": len([u for u in kullanicilar if u.get("rol") == "OGRETMEN"]),
        "toplam_ogrenci": len([u for u in kullanicilar if u.get("rol") == "OGRENCI"]),
        "toplam_veli": len([u for u in kullanicilar if u.get("rol") == "VELI"]),
        "toplam_atama": len(atamalar),
        "toplam_odev": len(odevler_l),
        "toplam_teslim": len(teslimler_l),
        "son_odevler": odevler_l[:6],
        "son_teslimler": teslimler_l[:6],
    })

    return render(request, "dashboard/panel.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def sifre_talepleri(request):
    talepler = sifre_talepleri_listele()

    context = ortak_context(request)
    context.update({
        "talepler": talepler,
        "bekleyen_sayisi": len([t for t in talepler if t.get("durum") == "BEKLIYOR"]),
    })

    return render(request, "password_requests/list.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def sifre_talebi_onayla_view(request, talep_id):
    talep = sifre_talebi_getir(talep_id)

    if not talep:
        messages.error(request, "Şifre talebi bulunamadı.")
        return redirect("sifre_talepleri")

    if talep.get("durum") != "BEKLIYOR":
        messages.error(request, "Bu talep için işlem yapılamaz.")
        return redirect("sifre_talepleri")

    sifre_talebi_onayla(talep_id)
    messages.success(request, "Şifre talebi onaylandı ve aktivasyon kodu üretildi.")
    return redirect("sifre_talepleri")


@giris_gerekli
@rol_gerekli("ADMIN")
def sifre_talebi_reddet_view(request, talep_id):
    talep = sifre_talebi_getir(talep_id)

    if not talep:
        messages.error(request, "Şifre talebi bulunamadı.")
        return redirect("sifre_talepleri")

    if talep.get("durum") != "BEKLIYOR":
        messages.error(request, "Bu talep için işlem yapılamaz.")
        return redirect("sifre_talepleri")

    sifre_talebi_reddet(talep_id)
    messages.success(request, "Şifre talebi reddedildi.")
    return redirect("sifre_talepleri")


@giris_gerekli
@rol_gerekli("OGRETMEN")
def ogretmen_paneli(request):
    kullanici = aktif_kullanici_al(request)
    ogretmen_id = kullanici["id"]

    atamalar = [a for a in ders_atamalarini_listele() if a.get("ogretmen_id") == ogretmen_id]
    odevler_l = [o for o in odevleri_listele() if o.get("ogretmen_id") == ogretmen_id]
    teslimler_l = [t for t in teslimleri_listele() if t.get("ogretmen_id") == ogretmen_id]

    context = ortak_context(request)
    context.update({
        "toplam_atama": len(atamalar),
        "toplam_odev": len(odevler_l),
        "toplam_teslim": len(teslimler_l),
        "kontrol_bekleyen": len([t for t in teslimler_l if t.get("puan") is None]),
        "odevler": odevler_l[:8],
        "teslimler": teslimler_l[:8],
    })

    return render(request, "panels/teacher.html", context)


@giris_gerekli
@rol_gerekli("OGRENCI")
def ogrenci_paneli(request):
    kullanici = aktif_kullanici_al(request)
    ogrenci_id = kullanici["id"]
    sinif_id = kullanici.get("sinif_id", "")

    odevler_l = [
        o for o in odevleri_listele()
        if o.get("sinif_id") == sinif_id and o.get("durum") == "AKTIF"
    ]

    teslimler_l = [
        t for t in teslimleri_listele()
        if t.get("ogrenci_id") == ogrenci_id
    ]

    odev_durumlari = []

    for odev in odevler_l:
        teslim = next((t for t in teslimler_l if t.get("odev_id") == odev.get("id")), None)
        odev_durumlari.append({
            "odev": odev,
            "teslim": teslim,
        })

    context = ortak_context(request)
    context.update({
        "sinif_adi": kullanici.get("sinif_ad", "Sınıf yok"),
        "toplam_odev": len(odevler_l),
        "toplam_teslim": len(teslimler_l),
        "notlanan": len([t for t in teslimler_l if t.get("puan") is not None]),
        "odev_durumlari": odev_durumlari,
        "teslimler": teslimler_l[:8],
    })

    return render(request, "panels/student.html", context)


@giris_gerekli
@rol_gerekli("VELI")
def veli_paneli(request):
    kullanici = aktif_kullanici_al(request)
    ogrenci_id = kullanici.get("ogrenci_id", "")
    ogrenci = belge_getir("users", ogrenci_id) if ogrenci_id else None

    if not ogrenci:
        context = ortak_context(request)
        context.update({
            "ogrenci_adi": "Öğrenci bağlı değil",
            "sinif_adi": "-",
            "toplam_odev": 0,
            "toplam_teslim": 0,
            "notlanan": 0,
            "odev_durumlari": [],
            "teslimler": [],
        })
        return render(request, "panels/parent.html", context)

    odevler_l = [
        o for o in odevleri_listele()
        if o.get("sinif_id") == ogrenci.get("sinif_id") and o.get("durum") == "AKTIF"
    ]

    teslimler_l = [
        t for t in teslimleri_listele()
        if t.get("ogrenci_id") == ogrenci.get("id")
    ]

    odev_durumlari = []

    for odev in odevler_l:
        teslim = next((t for t in teslimler_l if t.get("odev_id") == odev.get("id")), None)
        odev_durumlari.append({
            "odev": odev,
            "teslim": teslim,
        })

    context = ortak_context(request)
    context.update({
        "ogrenci_adi": ogrenci.get("ad_soyad", ""),
        "sinif_adi": ogrenci.get("sinif_ad", "Sınıf yok"),
        "toplam_odev": len(odevler_l),
        "toplam_teslim": len(teslimler_l),
        "notlanan": len([t for t in teslimler_l if t.get("puan") is not None]),
        "odev_durumlari": odev_durumlari,
        "teslimler": teslimler_l[:8],
    })

    return render(request, "panels/parent.html", context)


# =========================================================
# KULLANICILAR
# =========================================================

@giris_gerekli
@rol_gerekli("ADMIN")
def kullanicilar(request):
    arama = request.GET.get("arama", "").strip()
    rol_filtre = request.GET.get("rol", "").strip().upper()
    kullanicilar_l = kullanicilari_listele()
    kullanicilar_l = [u for u in kullanicilar_l if u.get("rol") != "ADMIN"]

    if rol_filtre in ["OGRETMEN", "OGRENCI", "VELI"]:
        kullanicilar_l = [u for u in kullanicilar_l if u.get("rol") == rol_filtre]

    for kullanici in kullanicilar_l:
        if kullanici.get("rol") == "OGRETMEN":
            kullanici["detay"] = f"No: {kullanici.get('ogretmen_no', '-')} / {kullanici.get('brans', '-')}"
        elif kullanici.get("rol") == "OGRENCI":
            veli_id = kullanici.get("veli_id")
            veli = belge_getir("users", veli_id) if veli_id else None
            veli_ad = veli.get("ad_soyad") if veli else "Veli bağlı değil"
            kullanici["detay"] = f"No: {kullanici.get('okul_no', '-')} / {kullanici.get('sinif_ad', 'Sınıf yok')} / {veli_ad}"
        elif kullanici.get("rol") == "VELI":
            kullanici["detay"] = f"Öğrenci: {kullanici.get('ogrenci_no', '-')} / {kullanici.get('yakinlik', 'Veli')}"
        else:
            kullanici["detay"] = "-"

    kullanicilar_l = filtrele_arama(
        kullanicilar_l,
        arama,
        ["ad_soyad", "giris_numarasi", "telefon", "detay"],
    )

    context = ortak_context(request)
    context.update({
        "kullanicilar": kullanicilar_l,
        "arama": arama,
        "rol_filtre": rol_filtre,
    })

    return render(request, "users/list.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def kullanici_ekle(request):
    siniflar_l = siniflari_listele(sadece_aktif=True)

    if request.method == "POST":
        rol = request.POST.get("rol", "").strip()
        ad_soyad = request.POST.get("ad_soyad", "").strip()
        telefon = request.POST.get("telefon", "").strip()
        sifre = request.POST.get("sifre", "").strip()
        aktif_mi = request.POST.get("aktif_mi") == "on"

        if rol not in ["OGRETMEN", "OGRENCI", "VELI"]:
            messages.error(request, "Geçerli bir rol seçmelisiniz.")
            return redirect("kullanici_ekle")

        if not ad_soyad or not sifre:
            messages.error(request, "Ad soyad ve şifre zorunludur.")
            return redirect("kullanici_ekle")

        if len(sifre) < 6:
            messages.error(request, "Şifre en az 6 karakter olmalıdır.")
            return redirect("kullanici_ekle")

        try:
            if rol == "OGRETMEN":
                ogretmen_no = request.POST.get("ogretmen_no", "").strip()
                brans = request.POST.get("brans", "").strip()

                if not ogretmen_no or not brans:
                    messages.error(request, "Öğretmen numarası ve branş zorunludur.")
                    return redirect("kullanici_ekle")

                kullanici_olustur(
                    rol="OGRETMEN",
                    ad_soyad=ad_soyad,
                    giris_numarasi=ogretmen_no,
                    sifre=sifre,
                    telefon=telefon,
                    aktif_mi=aktif_mi,
                    ekstra={
                        "ogretmen_no": ogretmen_no,
                        "brans": brans,
                    },
                )

            elif rol == "OGRENCI":
                okul_no = request.POST.get("okul_no", "").strip()
                sinif_id = request.POST.get("sinif_id", "").strip()
                sinif = sinif_getir(sinif_id) if sinif_id else None

                if not okul_no:
                    messages.error(request, "Öğrenci okul numarası zorunludur.")
                    return redirect("kullanici_ekle")

                kullanici_olustur(
                    rol="OGRENCI",
                    ad_soyad=ad_soyad,
                    giris_numarasi=okul_no,
                    sifre=sifre,
                    telefon=telefon,
                    aktif_mi=aktif_mi,
                    ekstra={
                        "okul_no": okul_no,
                        "sinif_id": sinif_id,
                        "sinif_ad": sinif.get("ad", "") if sinif else "",
                        "veli_id": "",
                    },
                )

            elif rol == "VELI":
                cocuk_okul_no = request.POST.get("cocuk_okul_no", "").strip()
                yakinlik = request.POST.get("yakinlik", "").strip()
                ogrenci = alan_ile_getir("users", "okul_no", cocuk_okul_no)

                if not cocuk_okul_no:
                    messages.error(request, "Çocuğunun okul numarası zorunludur.")
                    return redirect("kullanici_ekle")

                if not ogrenci or ogrenci.get("rol") != "OGRENCI":
                    messages.error(request, "Bu okul numarasına sahip öğrenci bulunamadı.")
                    return redirect("kullanici_ekle")

                veli = kullanici_olustur(
                    rol="VELI",
                    ad_soyad=ad_soyad,
                    giris_numarasi=veli_giris_numarasi_uret(cocuk_okul_no),
                    sifre=sifre,
                    telefon=telefon,
                    aktif_mi=aktif_mi,
                    ekstra={
                        "ogrenci_id": ogrenci["id"],
                        "ogrenci_ad": ogrenci.get("ad_soyad", ""),
                        "ogrenci_no": ogrenci.get("okul_no", ""),
                        "yakinlik": yakinlik,
                    },
                )

                kullanici_guncelle(ogrenci["id"], {
                    "veli_id": veli["id"],
                    "veli_ad": ad_soyad,
                })

            messages.success(request, "Kullanıcı başarıyla oluşturuldu.")
            return redirect("kullanicilar")

        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("kullanici_ekle")

    context = ortak_context(request)
    context.update({
        "baslik": "Kullanıcı Ekle",
        "buton": "Kullanıcıyı Kaydet",
        "kullanici": None,
        "secili_rol": "",
        "siniflar": siniflar_l,
    })

    return render(request, "users/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def kullanici_duzenle(request, user_id):
    kullanici = belge_getir("users", user_id)

    if not kullanici:
        messages.error(request, "Kullanıcı bulunamadı.")
        return redirect("kullanicilar")

    siniflar_l = siniflari_listele(sadece_aktif=True)

    if request.method == "POST":
        rol = request.POST.get("rol", "").strip()
        ad_soyad = request.POST.get("ad_soyad", "").strip()
        telefon = request.POST.get("telefon", "").strip()
        sifre = request.POST.get("sifre", "").strip()
        aktif_mi = request.POST.get("aktif_mi") == "on"

        if rol != kullanici.get("rol"):
            messages.error(request, "Kullanıcı rolü değiştirilemez.")
            return redirect("kullanici_duzenle", user_id=user_id)

        if not ad_soyad:
            messages.error(request, "Ad soyad zorunludur.")
            return redirect("kullanici_duzenle", user_id=user_id)

        try:
            veri = {
                "ad_soyad": ad_soyad,
                "telefon": telefon,
                "aktif_mi": aktif_mi,
            }

            if rol == "OGRETMEN":
                ogretmen_no = request.POST.get("ogretmen_no", "").strip()
                brans = request.POST.get("brans", "").strip()

                if not ogretmen_no or not brans:
                    messages.error(request, "Öğretmen numarası ve branş zorunludur.")
                    return redirect("kullanici_duzenle", user_id=user_id)

                veri.update({
                    "giris_numarasi": ogretmen_no,
                    "ogretmen_no": ogretmen_no,
                    "brans": brans,
                })

            elif rol == "OGRENCI":
                okul_no = request.POST.get("okul_no", "").strip()
                sinif_id = request.POST.get("sinif_id", "").strip()
                sinif = sinif_getir(sinif_id) if sinif_id else None

                if not okul_no:
                    messages.error(request, "Okul numarası zorunludur.")
                    return redirect("kullanici_duzenle", user_id=user_id)

                veri.update({
                    "giris_numarasi": okul_no,
                    "okul_no": okul_no,
                    "sinif_id": sinif_id,
                    "sinif_ad": sinif.get("ad", "") if sinif else "",
                })

            elif rol == "VELI":
                cocuk_okul_no = request.POST.get("cocuk_okul_no", "").strip()
                yakinlik = request.POST.get("yakinlik", "").strip()
                ogrenci = alan_ile_getir("users", "okul_no", cocuk_okul_no)

                if not ogrenci or ogrenci.get("rol") != "OGRENCI":
                    messages.error(request, "Bu okul numarasına ait öğrenci bulunamadı.")
                    return redirect("kullanici_duzenle", user_id=user_id)

                veri.update({
                    "giris_numarasi": veli_giris_numarasi_uret(cocuk_okul_no),
                    "ogrenci_id": ogrenci["id"],
                    "ogrenci_ad": ogrenci.get("ad_soyad", ""),
                    "ogrenci_no": ogrenci.get("okul_no", ""),
                    "yakinlik": yakinlik,
                })

                kullanici_guncelle(ogrenci["id"], {
                    "veli_id": user_id,
                    "veli_ad": ad_soyad,
                })

            kullanici_guncelle(user_id, veri)

            if sifre:
                if len(sifre) < 6:
                    messages.error(request, "Şifre en az 6 karakter olmalıdır.")
                    return redirect("kullanici_duzenle", user_id=user_id)

                kullanici_sifre_degistir(user_id, sifre)

            messages.success(request, "Kullanıcı başarıyla güncellendi.")
            return redirect("kullanicilar")

        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("kullanici_duzenle", user_id=user_id)

    context = ortak_context(request)
    context.update({
        "baslik": "Kullanıcı Düzenle",
        "buton": "Güncelle",
        "kullanici": kullanici,
        "secili_rol": kullanici.get("rol"),
        "siniflar": siniflar_l,
    })

    return render(request, "users/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def kullanici_sil(request, user_id):
    belge_sil("users", user_id)
    messages.success(request, "Kullanıcı silindi.")
    return redirect("kullanicilar")


# =========================================================
# SINIFLAR
# =========================================================

@giris_gerekli
@rol_gerekli("ADMIN")
def siniflar(request):
    arama = request.GET.get("arama", "").strip()
    siniflar_l = filtrele_arama(siniflari_listele(), arama, ["ad", "aciklama"])
    ogrenciler = [u for u in kullanicilari_listele() if u.get("rol") == "OGRENCI"]

    for sinif in siniflar_l:
        sinif_ogrencileri = [o for o in ogrenciler if o.get("sinif_id") == sinif.get("id")]
        kapasite = int(sinif.get("kapasite") or 30)
        sinif["kapasite"] = kapasite
        sinif["ogrenciler"] = sinif_ogrencileri
        sinif["ogrenci_sayisi"] = len(sinif_ogrencileri)
        sinif["bos_kontenjan"] = max(kapasite - len(sinif_ogrencileri), 0)
        sinif["doluluk_yuzde"] = min(round((len(sinif_ogrencileri) / kapasite) * 100), 100) if kapasite else 0

    context = ortak_context(request)
    context.update({
        "siniflar": siniflar_l,
        "arama": arama,
    })

    return render(request, "classes/list.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def sinif_ekle(request):
    if request.method == "POST":
        ad = request.POST.get("ad", "").strip().upper()
        aciklama = request.POST.get("aciklama", "").strip()
        aktif_mi = request.POST.get("aktif_mi") == "on"
        kapasite = sinif_kapasitesi_al(request)

        if not ad:
            messages.error(request, "Sınıf adı zorunludur.")
            return redirect("sinif_ekle")

        try:
            sinif_olustur(ad, aciklama, aktif_mi, kapasite)
            messages.success(request, "Sınıf başarıyla oluşturuldu.")
            return redirect("siniflar")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("sinif_ekle")

    context = ortak_context(request)
    context.update({
        "baslik": "Sınıf Ekle",
        "buton": "Sınıfı Kaydet",
        "sinif": None,
    })

    return render(request, "classes/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def sinif_duzenle(request, sinif_id):
    sinif = sinif_getir(sinif_id)

    if not sinif:
        messages.error(request, "Sınıf bulunamadı.")
        return redirect("siniflar")

    if request.method == "POST":
        ad = request.POST.get("ad", "").strip().upper()
        aciklama = request.POST.get("aciklama", "").strip()
        aktif_mi = request.POST.get("aktif_mi") == "on"
        kapasite = sinif_kapasitesi_al(request)

        if not ad:
            messages.error(request, "Sınıf adı zorunludur.")
            return redirect("sinif_duzenle", sinif_id=sinif_id)

        sinif_guncelle(sinif_id, ad, aciklama, aktif_mi, kapasite)
        messages.success(request, "Sınıf güncellendi.")
        return redirect("siniflar")

    context = ortak_context(request)
    context.update({
        "baslik": "Sınıf Düzenle",
        "buton": "Güncelle",
        "sinif": sinif,
    })

    return render(request, "classes/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def sinif_sil(request, sinif_id):
    fs_sinif_sil(sinif_id)
    messages.success(request, "Sınıf silindi.")
    return redirect("siniflar")


# =========================================================
# DERSLER
# =========================================================

@giris_gerekli
@rol_gerekli("ADMIN")
def dersler(request):
    arama = request.GET.get("arama", "").strip()
    dersler_l = filtrele_arama(dersleri_listele(), arama, ["ad", "kod"])

    context = ortak_context(request)
    context.update({
        "dersler": dersler_l,
        "arama": arama,
    })

    return render(request, "lessons/list.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def ders_ekle(request):
    if request.method == "POST":
        ad = request.POST.get("ad", "").strip()
        kod = request.POST.get("kod", "").strip().upper()
        aktif_mi = request.POST.get("aktif_mi") == "on"

        if not ad:
            messages.error(request, "Ders adı zorunludur.")
            return redirect("ders_ekle")

        try:
            ders_olustur(ad, kod, aktif_mi)
            messages.success(request, "Ders başarıyla oluşturuldu.")
            return redirect("dersler")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("ders_ekle")

    context = ortak_context(request)
    context.update({
        "baslik": "Ders Ekle",
        "buton": "Dersi Kaydet",
        "ders": None,
    })

    return render(request, "lessons/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def ders_duzenle(request, ders_id):
    ders = ders_getir(ders_id)

    if not ders:
        messages.error(request, "Ders bulunamadı.")
        return redirect("dersler")

    if request.method == "POST":
        ad = request.POST.get("ad", "").strip()
        kod = request.POST.get("kod", "").strip().upper()
        aktif_mi = request.POST.get("aktif_mi") == "on"

        if not ad:
            messages.error(request, "Ders adı zorunludur.")
            return redirect("ders_duzenle", ders_id=ders_id)

        ders_guncelle(ders_id, ad, kod, aktif_mi)
        messages.success(request, "Ders güncellendi.")
        return redirect("dersler")

    context = ortak_context(request)
    context.update({
        "baslik": "Ders Düzenle",
        "buton": "Güncelle",
        "ders": ders,
    })

    return render(request, "lessons/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def ders_sil(request, ders_id):
    fs_ders_sil(ders_id)
    messages.success(request, "Ders silindi.")
    return redirect("dersler")


# =========================================================
# DERS ATAMALARI
# =========================================================

@giris_gerekli
@rol_gerekli("ADMIN")
def ders_atamalari(request):
    arama = request.GET.get("arama", "").strip()
    atamalar = filtrele_arama(
        ders_atamalarini_listele(),
        arama,
        ["ogretmen_ad", "ogretmen_no", "sinif_ad", "ders_ad"],
    )

    context = ortak_context(request)
    context.update({
        "atamalar": atamalar,
        "arama": arama,
    })

    return render(request, "assignments/list.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def ders_atama_ekle(request):
    ogretmenler = [u for u in kullanicilari_listele() if u.get("rol") == "OGRETMEN" and u.get("aktif_mi")]
    siniflar_l = siniflari_listele(sadece_aktif=True)
    dersler_l = dersleri_listele(sadece_aktif=True)

    if request.method == "POST":
        ogretmen_id = request.POST.get("ogretmen_id", "").strip()
        sinif_id = request.POST.get("sinif_id", "").strip()
        ders_id = request.POST.get("ders_id", "").strip()
        aktif_mi = request.POST.get("aktif_mi") == "on"

        try:
            ders_atamasi_olustur(ogretmen_id, sinif_id, ders_id, aktif_mi)
            messages.success(request, "Ders ataması başarıyla oluşturuldu.")
            return redirect("ders_atamalari")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("ders_atama_ekle")

    context = ortak_context(request)
    context.update({
        "baslik": "Ders Ataması Ekle",
        "buton": "Atamayı Kaydet",
        "atama": None,
        "ogretmenler": ogretmenler,
        "siniflar": siniflar_l,
        "dersler": dersler_l,
    })

    return render(request, "assignments/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def ders_atama_duzenle(request, atama_id):
    atama = ders_atamasi_getir(atama_id)

    if not atama:
        messages.error(request, "Ders ataması bulunamadı.")
        return redirect("ders_atamalari")

    ogretmenler = [u for u in kullanicilari_listele() if u.get("rol") == "OGRETMEN" and u.get("aktif_mi")]
    siniflar_l = siniflari_listele(sadece_aktif=True)
    dersler_l = dersleri_listele(sadece_aktif=True)

    if request.method == "POST":
        ogretmen_id = request.POST.get("ogretmen_id", "").strip()
        sinif_id = request.POST.get("sinif_id", "").strip()
        ders_id = request.POST.get("ders_id", "").strip()
        aktif_mi = request.POST.get("aktif_mi") == "on"

        try:
            ders_atamasi_guncelle(atama_id, ogretmen_id, sinif_id, ders_id, aktif_mi)
            messages.success(request, "Ders ataması güncellendi.")
            return redirect("ders_atamalari")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("ders_atama_duzenle", atama_id=atama_id)

    context = ortak_context(request)
    context.update({
        "baslik": "Ders Ataması Düzenle",
        "buton": "Güncelle",
        "atama": atama,
        "ogretmenler": ogretmenler,
        "siniflar": siniflar_l,
        "dersler": dersler_l,
    })

    return render(request, "assignments/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def ders_atama_sil(request, atama_id):
    fs_ders_atamasi_sil(atama_id)
    messages.success(request, "Ders ataması silindi.")
    return redirect("ders_atamalari")


# =========================================================
# ÖDEVLER
# =========================================================

@giris_gerekli
def odevler(request):
    kullanici = aktif_kullanici_al(request)
    rol = kullanici.get("rol")
    arama = request.GET.get("arama", "").strip()

    odevler_l = odevleri_listele()

    if rol == "OGRETMEN":
        odevler_l = [o for o in odevler_l if o.get("ogretmen_id") == kullanici["id"]]

    elif rol == "OGRENCI":
        odevler_l = [
            o for o in odevler_l
            if o.get("sinif_id") == kullanici.get("sinif_id") and o.get("durum") == "AKTIF"
        ]

    elif rol == "VELI":
        ogrenci = belge_getir("users", kullanici.get("ogrenci_id", ""))
        if ogrenci:
            odevler_l = [
                o for o in odevler_l
                if o.get("sinif_id") == ogrenci.get("sinif_id") and o.get("durum") == "AKTIF"
            ]
        else:
            odevler_l = []

    odevler_l = filtrele_arama(
        odevler_l,
        arama,
        ["baslik", "aciklama", "sinif_ad", "ders_ad", "ogretmen_ad"],
    )

    context = ortak_context(request)
    context.update({
        "odevler": odevler_l,
        "arama": arama,
    })

    return render(request, "homeworks/list.html", context)


@giris_gerekli
@rol_gerekli("OGRETMEN")
def odev_ekle(request):
    kullanici = aktif_kullanici_al(request)

    atamalar = [
        a for a in ders_atamalarini_listele(sadece_aktif=True)
        if a.get("ogretmen_id") == kullanici["id"]
    ]

    if request.method == "POST":
        atama_id = request.POST.get("atama_id", "").strip()
        baslik = request.POST.get("baslik", "").strip()
        aciklama = request.POST.get("aciklama", "").strip()
        son_teslim_tarihi = request.POST.get("son_teslim_tarihi", "").strip()
        durum = request.POST.get("durum", "AKTIF").strip()

        if not baslik or not aciklama or not son_teslim_tarihi:
            messages.error(request, "Başlık, açıklama ve son teslim tarihi zorunludur.")
            return redirect("odev_ekle")

        try:
            gorsel_url = gorsel_data_url_al(request, "odev_gorsel") or ""
            odev_olustur(
                baslik=baslik,
                aciklama=aciklama,
                atama_id=atama_id,
                son_teslim_tarihi=son_teslim_tarihi,
                durum=durum,
                olusturan_id=kullanici["id"],
                gorsel_url=gorsel_url,
            )
            messages.success(request, "Ödev başarıyla oluşturuldu.")
            return redirect("odevler")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("odev_ekle")

    context = ortak_context(request)
    context.update({
        "baslik": "Ödev Ekle",
        "buton": "Ödevi Kaydet",
        "odev": None,
        "atamalar": atamalar,
        "tarih_degeri": "",
    })

    return render(request, "homeworks/form.html", context)


@giris_gerekli
@rol_gerekli("OGRETMEN")
def odev_duzenle(request, odev_id):
    kullanici = aktif_kullanici_al(request)
    odev = odev_getir(odev_id)

    if not odev or odev.get("ogretmen_id") != kullanici["id"]:
        messages.error(request, "Bu ödevi düzenleme yetkiniz yok.")
        return redirect("odevler")

    atamalar = [
        a for a in ders_atamalarini_listele(sadece_aktif=True)
        if a.get("ogretmen_id") == kullanici["id"]
    ]

    if request.method == "POST":
        atama_id = request.POST.get("atama_id", "").strip()
        baslik = request.POST.get("baslik", "").strip()
        aciklama = request.POST.get("aciklama", "").strip()
        son_teslim_tarihi = request.POST.get("son_teslim_tarihi", "").strip()
        durum = request.POST.get("durum", "AKTIF").strip()

        try:
            yeni_gorsel = gorsel_data_url_al(request, "odev_gorsel")
            gorsel_url = yeni_gorsel

            if yeni_gorsel is None and request.POST.get("gorseli_sil") == "on":
                gorsel_url = ""

            odev_guncelle(odev_id, baslik, aciklama, atama_id, son_teslim_tarihi, durum, gorsel_url)
            messages.success(request, "Ödev başarıyla güncellendi.")
            return redirect("odevler")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("odev_duzenle", odev_id=odev_id)

    context = ortak_context(request)
    context.update({
        "baslik": "Ödev Düzenle",
        "buton": "Güncelle",
        "odev": odev,
        "atamalar": atamalar,
        "tarih_degeri": odev.get("son_teslim_tarihi", ""),
    })

    return render(request, "homeworks/form.html", context)


@giris_gerekli
@rol_gerekli("OGRETMEN")
def odev_sil(request, odev_id):
    kullanici = aktif_kullanici_al(request)
    odev = odev_getir(odev_id)

    if not odev or odev.get("ogretmen_id") != kullanici["id"]:
        messages.error(request, "Bu ödevi silme yetkiniz yok.")
        return redirect("odevler")

    fs_odev_sil(odev_id)
    messages.success(request, "Ödev silindi.")
    return redirect("odevler")


# =========================================================
# TESLİMLER
# =========================================================

@giris_gerekli
def teslimler(request):
    kullanici = aktif_kullanici_al(request)
    rol = kullanici.get("rol")
    arama = request.GET.get("arama", "").strip()

    teslimler_l = teslimleri_listele()

    if rol == "OGRETMEN":
        teslimler_l = [t for t in teslimler_l if t.get("ogretmen_id") == kullanici["id"]]

    elif rol == "OGRENCI":
        teslimler_l = [t for t in teslimler_l if t.get("ogrenci_id") == kullanici["id"]]

    elif rol == "VELI":
        teslimler_l = [t for t in teslimler_l if t.get("ogrenci_id") == kullanici.get("ogrenci_id")]

    teslimler_l = filtrele_arama(
        teslimler_l,
        arama,
        ["ogrenci_ad", "ogrenci_no", "odev_baslik", "sinif_ad", "ders_ad"],
    )

    context = ortak_context(request)
    context.update({
        "teslimler": teslimler_l,
        "arama": arama,
    })

    return render(request, "submissions/list.html", context)


@giris_gerekli
@rol_gerekli("OGRENCI")
def teslim_ekle(request):
    kullanici = aktif_kullanici_al(request)

    odevler_l = [
        o for o in odevleri_listele()
        if o.get("sinif_id") == kullanici.get("sinif_id") and o.get("durum") == "AKTIF"
    ]

    if request.method == "POST":
        odev_id = request.POST.get("odev_id", "").strip()
        cevap_metni = request.POST.get("cevap_metni", "").strip()
        cevap_linki = request.POST.get("cevap_linki", "").strip()

        try:
            gorsel_url = gorsel_data_url_al(request, "teslim_gorsel") or ""
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("teslim_ekle")

        if not cevap_metni and not cevap_linki and not gorsel_url:
            messages.error(request, "Teslim için cevap metni, cevap linki veya görsel eklemelisiniz.")
            return redirect("teslim_ekle")

        try:
            teslim_olustur(
                odev_id=odev_id,
                ogrenci_id=kullanici["id"],
                cevap_metni=cevap_metni,
                cevap_linki=cevap_linki,
                durum="TESLIM_EDILDI",
                gorsel_url=gorsel_url,
            )
            messages.success(request, "Teslim başarıyla oluşturuldu.")
            return redirect("teslimler")
        except ValueError as hata:
            messages.error(request, str(hata))
            return redirect("teslim_ekle")

    context = ortak_context(request)
    context.update({
        "baslik": "Teslim Ekle",
        "buton": "Teslimi Kaydet",
        "teslim": None,
        "odevler": odevler_l,
    })

    return render(request, "submissions/form.html", context)


@giris_gerekli
@rol_gerekli("OGRETMEN")
def teslim_duzenle(request, teslim_id):
    kullanici = aktif_kullanici_al(request)
    teslim = teslim_getir(teslim_id)

    if not teslim or teslim.get("ogretmen_id") != kullanici["id"]:
        messages.error(request, "Bu teslimi kontrol etme yetkiniz yok.")
        return redirect("teslimler")

    odevler_l = [odev_getir(teslim.get("odev_id"))] if teslim.get("odev_id") else []

    if request.method == "POST":
        durum = request.POST.get("durum", "KONTROL_EDILDI").strip()
        puan = request.POST.get("puan", "").strip()
        ogretmen_notu = request.POST.get("ogretmen_notu", "").strip()

        if puan:
            try:
                puan_int = int(puan)
            except ValueError:
                messages.error(request, "Puan sayısal olmalıdır.")
                return redirect("teslim_duzenle", teslim_id=teslim_id)

            if puan_int < 0 or puan_int > 100:
                messages.error(request, "Puan 0 ile 100 arasında olmalıdır.")
                return redirect("teslim_duzenle", teslim_id=teslim_id)
        else:
            puan_int = None

        teslim_guncelle(teslim_id, {
            "durum": durum,
            "puan": puan_int,
            "ogretmen_notu": ogretmen_notu,
        })

        messages.success(request, "Teslim başarıyla kontrol edildi.")
        return redirect("teslimler")

    context = ortak_context(request)
    context.update({
        "baslik": "Teslim Kontrol Et",
        "buton": "Güncelle",
        "teslim": teslim,
        "odevler": odevler_l,
    })

    return render(request, "submissions/form.html", context)


@giris_gerekli
@rol_gerekli("ADMIN")
def teslim_sil(request, teslim_id):
    fs_teslim_sil(teslim_id)
    messages.success(request, "Teslim kaydı silindi.")
    return redirect("teslimler")


@giris_gerekli
@rol_gerekli("ADMIN")
def ogretmenler_api(request):
    ogretmenler = [
        {
            "id": kullanici.get("id"),
            "ad_soyad": kullanici.get("ad_soyad", ""),
            "ogretmen_no": kullanici.get("ogretmen_no", ""),
            "brans": kullanici.get("brans", ""),
            "aktif_mi": kullanici.get("aktif_mi", True),
        }
        for kullanici in kullanicilari_listele()
        if kullanici.get("rol") == "OGRETMEN"
    ]

    return JsonResponse({
        "api": "ogretmenler",
        "adet": len(ogretmenler),
        "sonuclar": ogretmenler,
    }, json_dumps_params={"ensure_ascii": False})
