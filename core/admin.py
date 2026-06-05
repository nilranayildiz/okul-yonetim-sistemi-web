from django.contrib import admin
from .models import (
    Profil,
    Sinif,
    Ders,
    Ogretmen,
    Ogrenci,
    Veli,
    OgretmenDersAtama,
    Odev,
    OdevTeslim,
)


admin.site.site_header = "Okul Yönetim Sistemi"
admin.site.site_title = "Okul Yönetim Sistemi"
admin.site.index_title = "Yönetim Paneli"


@admin.register(Profil)
class ProfilAdmin(admin.ModelAdmin):
    list_display = ("user", "rol", "telefon", "aktif_mi", "olusturma_tarihi")
    list_filter = ("rol", "aktif_mi")
    search_fields = ("user__username", "user__first_name", "telefon")


@admin.register(Sinif)
class SinifAdmin(admin.ModelAdmin):
    list_display = ("ad", "aktif_mi")
    list_filter = ("aktif_mi",)
    search_fields = ("ad",)


@admin.register(Ders)
class DersAdmin(admin.ModelAdmin):
    list_display = ("ad", "kod", "aktif_mi")
    list_filter = ("aktif_mi",)
    search_fields = ("ad", "kod")


@admin.register(Ogretmen)
class OgretmenAdmin(admin.ModelAdmin):
    list_display = ("ogretmen_no", "profil", "brans")
    search_fields = ("ogretmen_no", "profil__user__first_name", "brans")


@admin.register(Ogrenci)
class OgrenciAdmin(admin.ModelAdmin):
    list_display = ("okul_no", "profil", "sinif", "veli")
    list_filter = ("sinif",)
    search_fields = ("okul_no", "profil__user__first_name")


@admin.register(Veli)
class VeliAdmin(admin.ModelAdmin):
    list_display = ("profil", "yakinlik")
    search_fields = ("profil__user__first_name", "profil__telefon")


@admin.register(OgretmenDersAtama)
class OgretmenDersAtamaAdmin(admin.ModelAdmin):
    list_display = ("ogretmen", "sinif", "ders", "aktif_mi")
    list_filter = ("sinif", "ders", "aktif_mi")
    search_fields = (
        "ogretmen__ogretmen_no",
        "ogretmen__profil__user__first_name",
        "ders__ad",
        "sinif__ad",
    )


@admin.register(Odev)
class OdevAdmin(admin.ModelAdmin):
    list_display = ("baslik", "atama", "son_teslim_tarihi", "durum", "olusturan", "olusturma_tarihi")
    list_filter = ("durum", "atama__sinif", "atama__ders")
    search_fields = ("baslik", "aciklama")


@admin.register(OdevTeslim)
class OdevTeslimAdmin(admin.ModelAdmin):
    list_display = ("odev", "ogrenci", "durum", "puan", "teslim_tarihi")
    list_filter = ("durum", "odev__atama__sinif", "odev__atama__ders")
    search_fields = ("odev__baslik", "ogrenci__okul_no", "ogrenci__profil__user__first_name")