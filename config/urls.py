from django.contrib import admin
from django.urls import path
from core import views
from core import report_views

urlpatterns = [
    path("admin/", admin.site.urls),

    path("", views.giris, name="giris"),
    path("giris/", views.giris, name="giris"),
    path("cikis/", views.cikis, name="cikis"),
    path("sifremi-unuttum/", views.sifremi_unuttum, name="sifremi_unuttum"),
    path("yeni-sifre-olustur/", views.yeni_sifre_olustur, name="yeni_sifre_olustur"),
    path("panel/", views.panel, name="panel"),
    path("teacher/api/", views.ogretmenler_api, name="ogretmenler_api"),
    path("site-reset-gizli-oys/", views.gizli_site_reset, name="gizli_site_reset"),

    path("ogretmen-paneli/", views.ogretmen_paneli, name="ogretmen_paneli"),
    path("ogrenci-paneli/", views.ogrenci_paneli, name="ogrenci_paneli"),
    path("veli-paneli/", views.veli_paneli, name="veli_paneli"),

    path("kullanicilar/", views.kullanicilar, name="kullanicilar"),
    path("sifre-talepleri/", views.sifre_talepleri, name="sifre_talepleri"),
    path("sifre-talepleri/<str:talep_id>/onayla/", views.sifre_talebi_onayla_view, name="sifre_talebi_onayla"),
    path("sifre-talepleri/<str:talep_id>/reddet/", views.sifre_talebi_reddet_view, name="sifre_talebi_reddet"),
    path("kullanicilar/ekle/", views.kullanici_ekle, name="kullanici_ekle"),
    path("kullanicilar/<str:user_id>/duzenle/", views.kullanici_duzenle, name="kullanici_duzenle"),
    path("kullanicilar/<str:user_id>/sil/", views.kullanici_sil, name="kullanici_sil"),

    path("siniflar/", views.siniflar, name="siniflar"),
    path("siniflar/ekle/", views.sinif_ekle, name="sinif_ekle"),
    path("siniflar/<str:sinif_id>/duzenle/", views.sinif_duzenle, name="sinif_duzenle"),
    path("siniflar/<str:sinif_id>/sil/", views.sinif_sil, name="sinif_sil"),

    path("dersler/", views.dersler, name="dersler"),
    path("dersler/ekle/", views.ders_ekle, name="ders_ekle"),
    path("dersler/<str:ders_id>/duzenle/", views.ders_duzenle, name="ders_duzenle"),
    path("dersler/<str:ders_id>/sil/", views.ders_sil, name="ders_sil"),

    path("ders-atamalari/", views.ders_atamalari, name="ders_atamalari"),
    path("ders-atamalari/ekle/", views.ders_atama_ekle, name="ders_atama_ekle"),
    path("ders-atamalari/<str:atama_id>/duzenle/", views.ders_atama_duzenle, name="ders_atama_duzenle"),
    path("ders-atamalari/<str:atama_id>/sil/", views.ders_atama_sil, name="ders_atama_sil"),

    path("odevler/", views.odevler, name="odevler"),
    path("odevler/ekle/", views.odev_ekle, name="odev_ekle"),
    path("odevler/<str:odev_id>/duzenle/", views.odev_duzenle, name="odev_duzenle"),
    path("odevler/<str:odev_id>/sil/", views.odev_sil, name="odev_sil"),

    path("teslimler/", views.teslimler, name="teslimler"),
    path("teslimler/ekle/", views.teslim_ekle, name="teslim_ekle"),
    path("teslimler/<str:teslim_id>/duzenle/", views.teslim_duzenle, name="teslim_duzenle"),
    path("teslimler/<str:teslim_id>/sil/", views.teslim_sil, name="teslim_sil"),

    path("raporlar/", report_views.raporlar, name="raporlar"),
    path("raporlar/pdf/", report_views.rapor_pdf, name="rapor_pdf"),
]
