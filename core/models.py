from django.db import models
from django.contrib.auth.models import User


class Profil(models.Model):
    ROLLER = [
        ("ADMIN", "Admin"),
        ("OGRETMEN", "Öğretmen"),
        ("OGRENCI", "Öğrenci"),
        ("VELI", "Veli"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profil")
    rol = models.CharField(max_length=20, choices=ROLLER)
    telefon = models.CharField(max_length=20, blank=True, null=True)
    aktif_mi = models.BooleanField(default=True)
    olusturma_tarihi = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        ad = self.user.get_full_name() or self.user.username
        return f"{ad} - {self.get_rol_display()}"


class Sinif(models.Model):
    ad = models.CharField(max_length=20, unique=True)
    aciklama = models.TextField(blank=True, null=True)
    aktif_mi = models.BooleanField(default=True)

    def __str__(self):
        return self.ad


class Ders(models.Model):
    ad = models.CharField(max_length=100)
    kod = models.CharField(max_length=20, blank=True, null=True)
    aktif_mi = models.BooleanField(default=True)

    class Meta:
        unique_together = ("ad", "kod")
        verbose_name = "Ders"
        verbose_name_plural = "Dersler"

    def __str__(self):
        if self.kod:
            return f"{self.ad} ({self.kod})"
        return self.ad


class Ogretmen(models.Model):
    profil = models.OneToOneField(Profil, on_delete=models.CASCADE, related_name="ogretmen")
    ogretmen_no = models.CharField(max_length=30, unique=True, blank=True, null=True)
    brans = models.CharField(max_length=100)

    def __str__(self):
        ad = self.profil.user.get_full_name() or self.profil.user.username
        if self.ogretmen_no:
            return f"{self.ogretmen_no} - {ad}"
        return ad


class Veli(models.Model):
    profil = models.OneToOneField(Profil, on_delete=models.CASCADE, related_name="veli")
    yakinlik = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return self.profil.user.get_full_name() or self.profil.user.username


class Ogrenci(models.Model):
    profil = models.OneToOneField(Profil, on_delete=models.CASCADE, related_name="ogrenci")
    sinif = models.ForeignKey(Sinif, on_delete=models.SET_NULL, null=True, related_name="ogrenciler")
    okul_no = models.CharField(max_length=30, unique=True)
    veli = models.ForeignKey(Veli, on_delete=models.SET_NULL, blank=True, null=True, related_name="ogrenciler")

    def __str__(self):
        return f"{self.okul_no} - {self.profil.user.get_full_name()}"


class OgretmenDersAtama(models.Model):
    ogretmen = models.ForeignKey(Ogretmen, on_delete=models.CASCADE, related_name="ders_atamalari")
    sinif = models.ForeignKey(Sinif, on_delete=models.CASCADE, related_name="ders_atamalari")
    ders = models.ForeignKey(Ders, on_delete=models.CASCADE, related_name="ders_atamalari")
    aktif_mi = models.BooleanField(default=True)

    class Meta:
        unique_together = ("ogretmen", "sinif", "ders")
        verbose_name = "Ders Ataması"
        verbose_name_plural = "Ders Atamaları"

    def __str__(self):
        return f"{self.ogretmen.profil.user.get_full_name()} - {self.sinif} - {self.ders}"


class Odev(models.Model):
    DURUMLAR = [
        ("AKTIF", "Aktif"),
        ("PASIF", "Pasif"),
        ("TAMAMLANDI", "Tamamlandı"),
    ]

    baslik = models.CharField(max_length=150)
    aciklama = models.TextField()
    atama = models.ForeignKey(OgretmenDersAtama, on_delete=models.CASCADE, related_name="odevler")
    son_teslim_tarihi = models.DateTimeField()
    durum = models.CharField(max_length=20, choices=DURUMLAR, default="AKTIF")
    olusturan = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="olusturdugu_odevler")
    olusturma_tarihi = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ödev"
        verbose_name_plural = "Ödevler"

    def __str__(self):
        return self.baslik


class OdevTeslim(models.Model):
    DURUMLAR = [
        ("TESLIM_EDILDI", "Teslim Edildi"),
        ("GEC_TESLIM", "Geç Teslim"),
        ("KONTROL_EDILDI", "Kontrol Edildi"),
        ("REDDEDILDI", "Reddedildi"),
    ]

    odev = models.ForeignKey(Odev, on_delete=models.CASCADE, related_name="teslimler")
    ogrenci = models.ForeignKey(Ogrenci, on_delete=models.CASCADE, related_name="teslimler")
    cevap_metni = models.TextField(blank=True, null=True)
    cevap_linki = models.URLField(blank=True, null=True)
    durum = models.CharField(max_length=20, choices=DURUMLAR, default="TESLIM_EDILDI")
    puan = models.PositiveSmallIntegerField(blank=True, null=True)
    ogretmen_notu = models.TextField(blank=True, null=True)
    teslim_tarihi = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("odev", "ogrenci")
        verbose_name = "Ödev Teslimi"
        verbose_name_plural = "Ödev Teslimleri"

    def __str__(self):
        return f"{self.ogrenci} - {self.odev}"

    def puan_yazisi(self):
        if self.puan is None:
            return "Henüz not verilmedi"
        return f"{self.puan}/100"