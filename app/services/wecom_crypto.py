import base64
import hashlib
import json
import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from app.core.config import settings

logger = logging.getLogger(__name__)


class WeComCryptoError(ValueError):
    pass


@dataclass(frozen=True)
class WeComEncryptedPayload:
    encrypt: str
    to_user_name: str | None = None
    agent_id: str | None = None


class WeComCryptoService:
    def verify_url(self, msg_signature: str, timestamp: str, nonce: str, echostr: str) -> str:
        self._verify_signature(msg_signature, timestamp, nonce, echostr)
        return self._decrypt(echostr)

    def decrypt_message(
        self, msg_signature: str, timestamp: str, nonce: str, xml_body: str
    ) -> dict:
        encrypted_payload = self._parse_encrypted_xml(xml_body)
        self._verify_signature(msg_signature, timestamp, nonce, encrypted_payload.encrypt)
        decrypted = self._decrypt(encrypted_payload.encrypt)
        return self._parse_plain_payload(decrypted)

    def _verify_signature(self, signature: str, timestamp: str, nonce: str, encrypted: str) -> None:
        token = settings.wecom_token
        if not token:
            raise WeComCryptoError("WECOM_TOKEN is not configured")
        values = sorted([token, timestamp, nonce, encrypted])
        expected = hashlib.sha1("".join(values).encode()).hexdigest()
        if expected != signature:
            raise WeComCryptoError("Invalid WeCom callback signature")

    def _decrypt(self, encrypted: str) -> str:
        aes_key = settings.wecom_encoding_aes_key
        corp_id = settings.wecom_corp_id
        if not aes_key:
            raise WeComCryptoError("WECOM_ENCODING_AES_KEY is not configured")

        key = base64.b64decode(f"{aes_key}=")
        cipher = Cipher(algorithms.AES(key), modes.CBC(key[:16]))
        decryptor = cipher.decryptor()
        decrypted = decryptor.update(base64.b64decode(encrypted)) + decryptor.finalize()
        decrypted = self._strip_pkcs7_padding(decrypted)

        msg_len = int.from_bytes(decrypted[16:20], "big")
        msg = decrypted[20 : 20 + msg_len].decode("utf-8")
        received_id = decrypted[20 + msg_len :].decode("utf-8")
        if corp_id and received_id != corp_id:
            logger.warning(
                "WeCom receive id mismatch: expected=%s received=%s",
                corp_id,
                received_id,
            )
        return msg

    @staticmethod
    def _strip_pkcs7_padding(value: bytes) -> bytes:
        pad = value[-1]
        if pad < 1 or pad > 32:
            raise WeComCryptoError("Invalid AES padding")
        return value[:-pad]

    @staticmethod
    def _parse_encrypted_xml(xml_body: str) -> WeComEncryptedPayload:
        root = ET.fromstring(xml_body)
        encrypt = root.findtext("Encrypt")
        if not encrypt:
            raise WeComCryptoError("Missing Encrypt field")
        return WeComEncryptedPayload(
            encrypt=encrypt,
            to_user_name=root.findtext("ToUserName"),
            agent_id=root.findtext("AgentID"),
        )

    @staticmethod
    def _parse_plain_payload(payload: str) -> dict:
        payload = payload.strip()
        if payload.startswith("{"):
            return json.loads(payload)

        root = ET.fromstring(payload)
        return {child.tag: child.text for child in root}
