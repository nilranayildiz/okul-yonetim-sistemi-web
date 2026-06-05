import hashlib
import secrets


def sifre_hashle(sifre):
    """
    Firestore tarafında kullanıcı şifresini düz metin saklamamak için kullanılır.
    Basit ama güvenli bir salt + sha256 yapısıdır.
    """
    salt = secrets.token_hex(16)
    sifre_hash = hashlib.sha256((salt + sifre).encode("utf-8")).hexdigest()
    return f"{salt}${sifre_hash}"


def sifre_dogrula(girilen_sifre, kayitli_hash):
    """
    Girişte girilen şifreyi Firestore'daki hash ile karşılaştırır.
    """
    if not girilen_sifre or not kayitli_hash:
        return False

    try:
        salt, sifre_hash = kayitli_hash.split("$", 1)
    except ValueError:
        return False

    girilen_hash = hashlib.sha256((salt + girilen_sifre).encode("utf-8")).hexdigest()
    return girilen_hash == sifre_hash


def ad_soyad_parcala(ad_soyad):
    """
    Tek alan girilen Ad Soyad bilgisini Django/Firebase tarafında ayrı tutmak gerekirse parçalar.
    """
    ad_soyad = " ".join((ad_soyad or "").strip().split())

    if not ad_soyad:
        return "", ""

    parcalar = ad_soyad.split(" ")

    if len(parcalar) == 1:
        return parcalar[0], ""

    ad = " ".join(parcalar[:-1])
    soyad = parcalar[-1]
    return ad, soyad


def veli_giris_numarasi_uret(okul_no):
    """
    Veli giriş numarası standardı:
    veli-1001
    """
    okul_no = str(okul_no or "").strip()
    return f"veli-{okul_no}"