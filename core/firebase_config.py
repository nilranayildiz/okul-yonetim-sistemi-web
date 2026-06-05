import os

import firebase_admin
from django.conf import settings
from firebase_admin import credentials, firestore


_firestore_client = None


def _find_local_credential_file():
    base_dir = getattr(settings, "BASE_DIR", None)
    if not base_dir:
        return None

    known_names = (
        "firebase-service-account.json",
        "service-account.json",
        "firebase_credentials.json",
        "firebase-adminsdk.json",
    )

    for name in known_names:
        path = base_dir / name
        if path.exists():
            return str(path)

    parent_dir = base_dir.parent
    for name in known_names:
        path = parent_dir / "firebase" / name
        if path.exists():
            return str(path)

    json_files = list(base_dir.glob("*.json"))
    if len(json_files) == 1:
        return str(json_files[0])

    firebase_json_files = list((parent_dir / "firebase").glob("*.json"))
    if len(firebase_json_files) == 1:
        return str(firebase_json_files[0])

    return None


def get_firestore_db():
    global _firestore_client

    if _firestore_client is not None:
        return _firestore_client

    credential_path = (
        getattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
        or os.environ.get("FIREBASE_CREDENTIALS_PATH")
        or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        or _find_local_credential_file()
    )

    if not credential_path:
        raise RuntimeError(
            "Firebase anahtar yolu bulunamadi. "
            "cPanel ortam degiskenlerinde FIREBASE_CREDENTIALS_PATH degerini ayarlayin "
            "veya proje kokune service-account.json dosyasini koyun."
        )

    if not os.path.exists(credential_path):
        raise RuntimeError(f"Firebase JSON dosyasi bulunamadi: {credential_path}")

    if not firebase_admin._apps:
        cred = credentials.Certificate(credential_path)
        firebase_admin.initialize_app(cred)

    _firestore_client = firestore.client()
    return _firestore_client
