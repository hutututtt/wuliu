import ctypes
import json
from pathlib import Path
from typing import Any

from app.core.config import settings


class WeComAuditClient:
    def __init__(self) -> None:
        self._sdk: WeComAuditSdkAdapter | None = None

    def get_chat_data(self, seq: int, limit: int = 100) -> dict[str, Any]:
        if settings.wecom_audit_sample_path:
            sample_path = Path(settings.wecom_audit_sample_path)
            if sample_path.exists():
                payload = json.loads(sample_path.read_text())
                chatdata = payload.get("chatdata") or payload.get("chat_data") or payload
                if isinstance(chatdata, list):
                    rows = [
                        item
                        for item in chatdata
                        if int(item.get("seq") or item.get("msgseq") or 0) > seq
                    ][:limit]
                    return {"errcode": 0, "chatdata": rows}
                return payload
        if not settings.wecom_audit_enabled:
            return {"errcode": 0, "chatdata": [], "message": "audit sync disabled"}
        return self._sdk_adapter().get_chat_data(seq=seq, limit=limit)

    def decrypt_message(self, item: dict[str, Any]) -> dict[str, Any]:
        if "plain" in item and isinstance(item["plain"], dict):
            plain = item["plain"]
        elif "payload" in item and isinstance(item["payload"], dict):
            plain = item["payload"]
        elif item.get("encrypt_random_key") and item.get("encrypt_chat_msg"):
            plain = self._sdk_adapter().decrypt_chat_msg(
                item["encrypt_random_key"],
                item["encrypt_chat_msg"],
            )
        else:
            plain = item
        if "seq" not in plain and item.get("seq") is not None:
            plain = {**plain, "seq": item.get("seq")}
        return plain

    def download_media(self, sdkfileid: str) -> tuple[bytes, str, str | None]:
        return self._sdk_adapter().download_media(sdkfileid)

    def check_sdk(self) -> dict[str, Any]:
        if settings.wecom_audit_sample_path and Path(settings.wecom_audit_sample_path).exists():
            return {"mode": "sample", "ok": True, "sample_path": settings.wecom_audit_sample_path}
        if not settings.wecom_audit_enabled:
            return {"mode": "disabled", "ok": True}
        adapter = self._sdk_adapter()
        return {"mode": "sdk", "ok": True, "sdk_path": settings.wecom_audit_sdk_path}

    def _sdk_adapter(self) -> "WeComAuditSdkAdapter":
        if self._sdk is None:
            self._sdk = WeComAuditSdkAdapter()
        return self._sdk


class WeComAuditSdkAdapter:
    def __init__(self) -> None:
        if not settings.wecom_audit_sdk_path:
            raise NotImplementedError(
                "WECOM_AUDIT_SDK_PATH is required for real WeCom audit sync. "
                "Keep WECOM_AUDIT_SAMPLE_PATH for local sample testing."
            )
        if not settings.wecom_corp_id or not settings.wecom_audit_secret:
            raise NotImplementedError("WECOM_CORP_ID and WECOM_AUDIT_SECRET are required.")
        private_key_path = Path(settings.wecom_audit_private_key_path)
        if not private_key_path.exists():
            raise NotImplementedError("WECOM_AUDIT_PRIVATE_KEY_PATH does not exist.")

        self.private_key = private_key_path.read_text()
        self.lib = ctypes.CDLL(settings.wecom_audit_sdk_path)
        self._configure_signatures()
        self.sdk = self._new_sdk()
        init_err = self.lib.Init(
            self.sdk,
            settings.wecom_corp_id.encode(),
            settings.wecom_audit_secret.encode(),
        )
        if init_err != 0:
            raise RuntimeError(f"WeCom audit SDK Init failed: {init_err}")

    def get_chat_data(self, *, seq: int, limit: int = 100) -> dict[str, Any]:
        slice_obj = self._new_slice()
        try:
            err = self.lib.GetChatData(
                self.sdk,
                ctypes.c_ulonglong(seq),
                ctypes.c_uint(limit),
                None,
                None,
                ctypes.c_int(5),
                slice_obj,
            )
            if err != 0:
                return {"errcode": err, "chatdata": []}
            content = self._slice_content(slice_obj)
            payload = json.loads(content or "{}")
            return payload
        finally:
            self._free_slice(slice_obj)

    def decrypt_chat_msg(self, encrypt_random_key: str, encrypt_chat_msg: str) -> dict[str, Any]:
        slice_obj = self._new_slice()
        try:
            err = self.lib.DecryptData(
                self.private_key.encode(),
                encrypt_random_key.encode(),
                encrypt_chat_msg.encode(),
                slice_obj,
            )
            if err != 0:
                raise RuntimeError(f"WeCom audit SDK DecryptData failed: {err}")
            return json.loads(self._slice_content(slice_obj) or "{}")
        finally:
            self._free_slice(slice_obj)

    def download_media(self, sdkfileid: str) -> tuple[bytes, str, str | None]:
        raise NotImplementedError("Media download will be wired after basic chat sync is verified.")

    def _new_sdk(self):
        return self.lib.NewSdk()

    def _new_slice(self):
        return self.lib.NewSlice()

    def _slice_content(self, slice_obj) -> str:
        raw = self.lib.GetContentFromSlice(slice_obj)
        return raw.decode("utf-8") if raw else ""

    def _free_slice(self, slice_obj) -> None:
        if hasattr(self.lib, "FreeSlice"):
            self.lib.FreeSlice(slice_obj)

    def _configure_signatures(self) -> None:
        self.lib.NewSdk.restype = ctypes.c_void_p
        self.lib.NewSlice.restype = ctypes.c_void_p
        self.lib.Init.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        self.lib.Init.restype = ctypes.c_int
        self.lib.GetChatData.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulonglong,
            ctypes.c_uint,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_void_p,
        ]
        self.lib.GetChatData.restype = ctypes.c_int
        self.lib.DecryptData.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_void_p,
        ]
        self.lib.DecryptData.restype = ctypes.c_int
        self.lib.GetContentFromSlice.argtypes = [ctypes.c_void_p]
        self.lib.GetContentFromSlice.restype = ctypes.c_char_p
        if hasattr(self.lib, "FreeSlice"):
            self.lib.FreeSlice.argtypes = [ctypes.c_void_p]
            self.lib.FreeSlice.restype = None
