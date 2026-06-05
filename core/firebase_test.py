from datetime import datetime

from .firebase_config import get_firestore_db


def firebase_baglanti_testi():
    db = get_firestore_db()

    test_data = {
        "mesaj": "Firebase bağlantısı başarılı.",
        "tarih": datetime.now().isoformat(),
        "proje": "Okul Yönetim Sistemi",
    }

    db.collection("system_tests").document("django_connection_test").set(test_data)

    okunan_veri = db.collection("system_tests").document("django_connection_test").get()

    if not okunan_veri.exists:
        return False, "Test verisi Firestore'a yazıldı ama geri okunamadı."

    return True, okunan_veri.to_dict()