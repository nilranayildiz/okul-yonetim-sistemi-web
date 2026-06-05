from datetime import datetime, timezone
import secrets

from google.cloud.firestore_v1 import FieldFilter

from .firebase_config import get_firestore_db
from .firebase_auth_helpers import sifre_hashle, veli_giris_numarasi_uret


def simdi_iso():
    return datetime.now(timezone.utc).isoformat()


def belgeye_id_ekle(doc):
    veri = doc.to_dict() or {}
    veri["id"] = doc.id
    return veri


def koleksiyon_ref(koleksiyon_adi):
    db = get_firestore_db()
    return db.collection(koleksiyon_adi)


def belge_ref(koleksiyon_adi, belge_id):
    db = get_firestore_db()
    return db.collection(koleksiyon_adi).document(str(belge_id))


def belge_getir(koleksiyon_adi, belge_id):
    doc = belge_ref(koleksiyon_adi, belge_id).get()

    if not doc.exists:
        return None

    return belgeye_id_ekle(doc)


def tumunu_listele(koleksiyon_adi, sirala_alan=None, ters=False):
    ref = koleksiyon_ref(koleksiyon_adi)

    if sirala_alan:
        direction = "DESCENDING" if ters else "ASCENDING"
        ref = ref.order_by(sirala_alan, direction=direction)

    return [belgeye_id_ekle(doc) for doc in ref.stream()]


def alan_ile_getir(koleksiyon_adi, alan, deger):
    docs = (
        koleksiyon_ref(koleksiyon_adi)
        .where(filter=FieldFilter(alan, "==", deger))
        .limit(1)
        .stream()
    )

    for doc in docs:
        return belgeye_id_ekle(doc)

    return None


def alan_ile_listele(koleksiyon_adi, alan, deger):
    docs = (
        koleksiyon_ref(koleksiyon_adi)
        .where(filter=FieldFilter(alan, "==", deger))
        .stream()
    )

    return [belgeye_id_ekle(doc) for doc in docs]


def belge_ekle(koleksiyon_adi, veri):
    veri = veri.copy()
    veri["created_at"] = veri.get("created_at") or simdi_iso()
    veri["updated_at"] = simdi_iso()

    doc_ref = koleksiyon_ref(koleksiyon_adi).document()
    doc_ref.set(veri)

    veri["id"] = doc_ref.id
    return veri


def belge_guncelle(koleksiyon_adi, belge_id, veri):
    veri = veri.copy()
    veri["updated_at"] = simdi_iso()

    ref = belge_ref(koleksiyon_adi, belge_id)
    ref.update(veri)

    return belge_getir(koleksiyon_adi, belge_id)


def belge_sil(koleksiyon_adi, belge_id):
    belge_ref(koleksiyon_adi, belge_id).delete()
    return True


RESET_KOLEKSIYONLARI = [
    "password_requests",
    "submissions",
    "homeworks",
    "teacher_assignments",
    "lessons",
    "classes",
    "users",
]


def proje_sifirlama_onizleme():
    return {
        koleksiyon: len(tumunu_listele(koleksiyon))
        for koleksiyon in RESET_KOLEKSIYONLARI
    }


def proje_verilerini_sifirla():
    db = get_firestore_db()
    sonuc = {}

    for koleksiyon in RESET_KOLEKSIYONLARI:
        docs = list(koleksiyon_ref(koleksiyon).stream())
        sonuc[koleksiyon] = len(docs)

        batch = db.batch()
        batch_count = 0

        for doc in docs:
            batch.delete(doc.reference)
            batch_count += 1

            if batch_count == 450:
                batch.commit()
                batch = db.batch()
                batch_count = 0

        if batch_count:
            batch.commit()

    return sonuc


# =========================================================
# USERS
# =========================================================

def kullanici_giris_numarasi_var_mi(giris_numarasi, haric_id=None):
    kullanici = alan_ile_getir("users", "giris_numarasi", giris_numarasi)

    if not kullanici:
        return False

    if haric_id and kullanici["id"] == haric_id:
        return False

    return True


def kullanici_olustur(
    rol,
    ad_soyad,
    giris_numarasi,
    sifre,
    telefon="",
    aktif_mi=True,
    ekstra=None,
):
    if kullanici_giris_numarasi_var_mi(giris_numarasi):
        raise ValueError("Bu giriş numarası zaten kullanılıyor.")

    veri = {
        "rol": rol,
        "ad_soyad": ad_soyad,
        "giris_numarasi": giris_numarasi,
        "sifre_hash": sifre_hashle(sifre),
        "telefon": telefon or "",
        "aktif_mi": bool(aktif_mi),
    }

    if ekstra:
        veri.update(ekstra)

    return belge_ekle("users", veri)


def kullanici_guncelle(user_id, veri):
    yeni_giris = veri.get("giris_numarasi")

    if yeni_giris and kullanici_giris_numarasi_var_mi(yeni_giris, haric_id=user_id):
        raise ValueError("Bu giriş numarası başka bir kullanıcı tarafından kullanılıyor.")

    return belge_guncelle("users", user_id, veri)


def kullanici_sifre_degistir(user_id, yeni_sifre):
    return belge_guncelle("users", user_id, {
        "sifre_hash": sifre_hashle(yeni_sifre)
    })


def kullanici_giris_numarasina_gore_getir(giris_numarasi):
    return alan_ile_getir("users", "giris_numarasi", giris_numarasi)


def kullanicilari_listele():
    kullanicilar = tumunu_listele("users", "ad_soyad")

    rol_sirasi = {
        "OGRETMEN": 1,
        "OGRENCI": 2,
        "VELI": 3,
        "ADMIN": 9,
    }

    return sorted(
        kullanicilar,
        key=lambda x: (rol_sirasi.get(x.get("rol"), 99), x.get("ad_soyad", "")),
    )


# =========================================================
# PASSWORD REQUESTS
# =========================================================

def sifre_talepleri_listele():
    return tumunu_listele("password_requests", "created_at", ters=True)


def sifre_talebi_getir(talep_id):
    return belge_getir("password_requests", talep_id)


def sifre_talebi_olustur(kullanici):
    mevcutlar = tumunu_listele("password_requests")

    for talep in mevcutlar:
        if talep.get("user_id") == kullanici.get("id") and talep.get("durum") in ["BEKLIYOR", "ONAYLANDI"]:
            raise ValueError("Bu kullanıcı için zaten aktif bir şifre talebi var.")

    return belge_ekle("password_requests", {
        "user_id": kullanici.get("id", ""),
        "ad_soyad": kullanici.get("ad_soyad", ""),
        "giris_numarasi": kullanici.get("giris_numarasi", ""),
        "rol": kullanici.get("rol", ""),
        "durum": "BEKLIYOR",
        "aktif_mi": True,
        "aktivasyon_kodu": "",
        "islem_tarihi": "",
    })


def sifre_talebi_onayla(talep_id):
    kod = secrets.token_urlsafe(8).replace("-", "").replace("_", "")[:10].upper()

    return belge_guncelle("password_requests", talep_id, {
        "durum": "ONAYLANDI",
        "aktif_mi": True,
        "aktivasyon_kodu": kod,
        "islem_tarihi": simdi_iso(),
    })


def sifre_talebi_reddet(talep_id):
    return belge_guncelle("password_requests", talep_id, {
        "durum": "REDDEDILDI",
        "aktif_mi": False,
        "aktivasyon_kodu": "",
        "islem_tarihi": simdi_iso(),
    })


def sifre_talebi_kullan(talep_id):
    return belge_guncelle("password_requests", talep_id, {
        "durum": "KULLANILDI",
        "aktif_mi": False,
        "aktivasyon_kodu": "",
        "islem_tarihi": simdi_iso(),
    })


def aktif_sifre_talebi_kodla_getir(user_id, aktivasyon_kodu):
    aktivasyon_kodu = (aktivasyon_kodu or "").strip().upper()

    for talep in tumunu_listele("password_requests"):
        if (
            talep.get("user_id") == user_id
            and talep.get("durum") == "ONAYLANDI"
            and talep.get("aktif_mi", True)
            and talep.get("aktivasyon_kodu") == aktivasyon_kodu
        ):
            return talep

    return None


# =========================================================
# CLASSES
# =========================================================

def sinif_olustur(ad, aciklama="", aktif_mi=True, kapasite=30):
    mevcut = alan_ile_getir("classes", "ad", ad)

    if mevcut:
        raise ValueError("Bu sınıf zaten kayıtlı.")

    return belge_ekle("classes", {
        "ad": ad,
        "aciklama": aciklama or "",
        "kapasite": int(kapasite or 30),
        "aktif_mi": bool(aktif_mi),
    })


def siniflari_listele(sadece_aktif=False):
    siniflar = tumunu_listele("classes", "ad")

    if sadece_aktif:
        siniflar = [s for s in siniflar if s.get("aktif_mi")]

    return siniflar


def sinif_getir(sinif_id):
    return belge_getir("classes", sinif_id)


def sinif_guncelle(sinif_id, ad, aciklama="", aktif_mi=True, kapasite=30):
    return belge_guncelle("classes", sinif_id, {
        "ad": ad,
        "aciklama": aciklama or "",
        "kapasite": int(kapasite or 30),
        "aktif_mi": bool(aktif_mi),
    })


def sinif_sil(sinif_id):
    return belge_sil("classes", sinif_id)


# =========================================================
# LESSONS
# =========================================================

def ders_olustur(ad, kod="", aktif_mi=True):
    mevcutlar = tumunu_listele("lessons")

    for ders in mevcutlar:
        if ders.get("ad") == ad and (ders.get("kod") or "") == (kod or ""):
            raise ValueError("Bu ders zaten kayıtlı.")

    return belge_ekle("lessons", {
        "ad": ad,
        "kod": kod or "",
        "aktif_mi": bool(aktif_mi),
    })


def dersleri_listele(sadece_aktif=False):
    dersler = tumunu_listele("lessons", "ad")

    if sadece_aktif:
        dersler = [d for d in dersler if d.get("aktif_mi")]

    return dersler


def ders_getir(ders_id):
    return belge_getir("lessons", ders_id)


def ders_guncelle(ders_id, ad, kod="", aktif_mi=True):
    return belge_guncelle("lessons", ders_id, {
        "ad": ad,
        "kod": kod or "",
        "aktif_mi": bool(aktif_mi),
    })


def ders_sil(ders_id):
    return belge_sil("lessons", ders_id)


# =========================================================
# TEACHER ASSIGNMENTS
# =========================================================

def ders_atamasi_olustur(ogretmen_id, sinif_id, ders_id, aktif_mi=True):
    atamalar = tumunu_listele("teacher_assignments")

    for atama in atamalar:
        if (
            atama.get("ogretmen_id") == ogretmen_id
            and atama.get("sinif_id") == sinif_id
            and atama.get("ders_id") == ders_id
        ):
            raise ValueError("Bu öğretmen için aynı sınıf ve ders ataması zaten var.")

    ogretmen = belge_getir("users", ogretmen_id)
    sinif = belge_getir("classes", sinif_id)
    ders = belge_getir("lessons", ders_id)

    if not ogretmen or ogretmen.get("rol") != "OGRETMEN":
        raise ValueError("Geçerli bir öğretmen seçmelisiniz.")

    if not sinif:
        raise ValueError("Geçerli bir sınıf seçmelisiniz.")

    if not ders:
        raise ValueError("Geçerli bir ders seçmelisiniz.")

    return belge_ekle("teacher_assignments", {
        "ogretmen_id": ogretmen_id,
        "ogretmen_ad": ogretmen.get("ad_soyad", ""),
        "ogretmen_no": ogretmen.get("ogretmen_no", ""),
        "sinif_id": sinif_id,
        "sinif_ad": sinif.get("ad", ""),
        "ders_id": ders_id,
        "ders_ad": ders.get("ad", ""),
        "aktif_mi": bool(aktif_mi),
    })


def ders_atamalarini_listele(sadece_aktif=False):
    atamalar = tumunu_listele("teacher_assignments", "sinif_ad")

    if sadece_aktif:
        atamalar = [a for a in atamalar if a.get("aktif_mi")]

    return atamalar


def ders_atamasi_getir(atama_id):
    return belge_getir("teacher_assignments", atama_id)


def ders_atamasi_guncelle(atama_id, ogretmen_id, sinif_id, ders_id, aktif_mi=True):
    ogretmen = belge_getir("users", ogretmen_id)
    sinif = belge_getir("classes", sinif_id)
    ders = belge_getir("lessons", ders_id)

    if not ogretmen or ogretmen.get("rol") != "OGRETMEN":
        raise ValueError("Geçerli bir öğretmen seçmelisiniz.")

    if not sinif:
        raise ValueError("Geçerli bir sınıf seçmelisiniz.")

    if not ders:
        raise ValueError("Geçerli bir ders seçmelisiniz.")

    return belge_guncelle("teacher_assignments", atama_id, {
        "ogretmen_id": ogretmen_id,
        "ogretmen_ad": ogretmen.get("ad_soyad", ""),
        "ogretmen_no": ogretmen.get("ogretmen_no", ""),
        "sinif_id": sinif_id,
        "sinif_ad": sinif.get("ad", ""),
        "ders_id": ders_id,
        "ders_ad": ders.get("ad", ""),
        "aktif_mi": bool(aktif_mi),
    })


def ders_atamasi_sil(atama_id):
    return belge_sil("teacher_assignments", atama_id)


# =========================================================
# HOMEWORKS
# =========================================================

def odev_olustur(
    baslik,
    aciklama,
    atama_id,
    son_teslim_tarihi,
    durum="AKTIF",
    olusturan_id="",
    gorsel_url="",
):
    atama = belge_getir("teacher_assignments", atama_id)

    if not atama:
        raise ValueError("Geçerli bir ders ataması seçmelisiniz.")

    return belge_ekle("homeworks", {
        "baslik": baslik,
        "aciklama": aciklama,
        "atama_id": atama_id,
        "sinif_id": atama.get("sinif_id", ""),
        "sinif_ad": atama.get("sinif_ad", ""),
        "ders_id": atama.get("ders_id", ""),
        "ders_ad": atama.get("ders_ad", ""),
        "ogretmen_id": atama.get("ogretmen_id", ""),
        "ogretmen_ad": atama.get("ogretmen_ad", ""),
        "son_teslim_tarihi": son_teslim_tarihi,
        "durum": durum,
        "olusturan_id": olusturan_id or "",
        "gorsel_url": gorsel_url or "",
    })


def odevleri_listele():
    return tumunu_listele("homeworks", "created_at", ters=True)


def odev_getir(odev_id):
    return belge_getir("homeworks", odev_id)


def odev_guncelle(
    odev_id,
    baslik,
    aciklama,
    atama_id,
    son_teslim_tarihi,
    durum="AKTIF",
    gorsel_url=None,
):
    atama = belge_getir("teacher_assignments", atama_id)

    if not atama:
        raise ValueError("Geçerli bir ders ataması seçmelisiniz.")

    veri = {
        "baslik": baslik,
        "aciklama": aciklama,
        "atama_id": atama_id,
        "sinif_id": atama.get("sinif_id", ""),
        "sinif_ad": atama.get("sinif_ad", ""),
        "ders_id": atama.get("ders_id", ""),
        "ders_ad": atama.get("ders_ad", ""),
        "ogretmen_id": atama.get("ogretmen_id", ""),
        "ogretmen_ad": atama.get("ogretmen_ad", ""),
        "son_teslim_tarihi": son_teslim_tarihi,
        "durum": durum,
    }

    if gorsel_url is not None:
        veri["gorsel_url"] = gorsel_url or ""

    return belge_guncelle("homeworks", odev_id, veri)


def odev_sil(odev_id):
    return belge_sil("homeworks", odev_id)


# =========================================================
# SUBMISSIONS
# =========================================================

def teslim_olustur(
    odev_id,
    ogrenci_id,
    cevap_metni="",
    cevap_linki="",
    durum="TESLIM_EDILDI",
    gorsel_url="",
):
    odev = belge_getir("homeworks", odev_id)
    ogrenci = belge_getir("users", ogrenci_id)

    if not odev:
        raise ValueError("Geçerli bir ödev seçmelisiniz.")

    if not ogrenci or ogrenci.get("rol") != "OGRENCI":
        raise ValueError("Geçerli bir öğrenci seçmelisiniz.")

    mevcutlar = tumunu_listele("submissions")

    for teslim in mevcutlar:
        if teslim.get("odev_id") == odev_id and teslim.get("ogrenci_id") == ogrenci_id:
            raise ValueError("Bu öğrenci bu ödevi zaten teslim etmiş.")

    return belge_ekle("submissions", {
        "odev_id": odev_id,
        "odev_baslik": odev.get("baslik", ""),
        "sinif_id": odev.get("sinif_id", ""),
        "sinif_ad": odev.get("sinif_ad", ""),
        "ders_id": odev.get("ders_id", ""),
        "ders_ad": odev.get("ders_ad", ""),
        "ogretmen_id": odev.get("ogretmen_id", ""),
        "ogretmen_ad": odev.get("ogretmen_ad", ""),
        "ogrenci_id": ogrenci_id,
        "ogrenci_ad": ogrenci.get("ad_soyad", ""),
        "ogrenci_no": ogrenci.get("okul_no", ""),
        "cevap_metni": cevap_metni or "",
        "cevap_linki": cevap_linki or "",
        "gorsel_url": gorsel_url or "",
        "durum": durum,
        "puan": None,
        "ogretmen_notu": "",
        "teslim_tarihi": simdi_iso(),
    })


def teslimleri_listele():
    return tumunu_listele("submissions", "created_at", ters=True)


def teslim_getir(teslim_id):
    return belge_getir("submissions", teslim_id)


def teslim_guncelle(teslim_id, veri):
    return belge_guncelle("submissions", teslim_id, veri)


def teslim_sil(teslim_id):
    return belge_sil("submissions", teslim_id)


# =========================================================
# QUICK SEED / TEST
# =========================================================

def firebase_ornek_veri_olustur():
    """
    Bağlantıdan sonra Firestore'a örnek okul verisi basmak için kullanılabilir.
    Aynı giriş numaraları varsa hata vermesin diye kontrollü çalışır.
    """

    if not alan_ile_getir("users", "giris_numarasi", "admin"):
        kullanici_olustur(
            rol="ADMIN",
            ad_soyad="Sistem Yöneticisi",
            giris_numarasi="admin",
            sifre="123456",
            telefon="",
            aktif_mi=True,
        )

    if not alan_ile_getir("classes", "ad", "9A"):
        sinif_olustur("9A", "9. sınıf A şubesi", True)

    if not alan_ile_getir("lessons", "ad", "Matematik"):
        ders_olustur("Matematik", "MAT", True)

    return True
