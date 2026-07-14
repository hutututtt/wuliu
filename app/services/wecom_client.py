from typing import Any
from urllib.parse import unquote

import httpx

from app.core.config import settings


class WeComClient:
    base_url = "https://qyapi.weixin.qq.com"

    def __init__(self) -> None:
        self._access_tokens: dict[str, str] = {}

    async def get_access_token(self, secret: str | None = None) -> str:
        corpsecret = secret or settings.wecom_kf_secret
        if corpsecret in self._access_tokens:
            return self._access_tokens[corpsecret]
        async with httpx.AsyncClient(base_url=self.base_url, timeout=10) as client:
            response = await client.get(
                "/cgi-bin/gettoken",
                params={"corpid": settings.wecom_corp_id, "corpsecret": corpsecret},
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom gettoken failed: {payload}")
        self._access_tokens[corpsecret] = payload["access_token"]
        return self._access_tokens[corpsecret]

    async def sync_kf_messages(
        self,
        cursor: str | None = None,
        token: str | None = None,
        limit: int = 1000,
        open_kfid: str | None = None,
    ) -> dict[str, Any]:
        access_token = await self.get_access_token()
        body: dict[str, Any] = {"limit": limit}
        if cursor:
            body["cursor"] = cursor
        if token:
            body["token"] = token
        if open_kfid:
            body["open_kfid"] = open_kfid
        async with httpx.AsyncClient(base_url=self.base_url, timeout=20) as client:
            response = await client.post(
                "/cgi-bin/kf/sync_msg",
                params={"access_token": access_token},
                json=body,
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom kf/sync_msg failed: {payload}")
        return payload

    async def batch_get_kf_customers(self, external_userids: list[str]) -> dict[str, Any]:
        if not external_userids:
            return {"customer_list": []}
        access_token = await self.get_access_token()
        body = {"external_userid_list": external_userids[:100]}
        async with httpx.AsyncClient(base_url=self.base_url, timeout=10) as client:
            response = await client.post(
                "/cgi-bin/kf/customer/batchget",
                params={"access_token": access_token},
                json=body,
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom kf/customer/batchget failed: {payload}")
        return payload

    async def get_external_contact(self, external_userid: str) -> dict[str, Any]:
        access_token = await self.get_access_token(settings.wecom_contact_secret)
        async with httpx.AsyncClient(base_url=self.base_url, timeout=10) as client:
            response = await client.get(
                "/cgi-bin/externalcontact/get",
                params={"access_token": access_token, "external_userid": external_userid},
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom externalcontact/get failed: {payload}")
        return payload

    async def list_group_chats(
        self,
        cursor: str | None = None,
        limit: int = 100,
        status_filter: int = 0,
    ) -> dict[str, Any]:
        access_token = await self.get_access_token(settings.wecom_contact_secret)
        body: dict[str, Any] = {"limit": limit, "status_filter": status_filter}
        if cursor:
            body["cursor"] = cursor
        async with httpx.AsyncClient(base_url=self.base_url, timeout=15) as client:
            response = await client.post(
                "/cgi-bin/externalcontact/groupchat/list",
                params={"access_token": access_token},
                json=body,
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom externalcontact/groupchat/list failed: {payload}")
        return payload

    async def get_group_chat(self, chat_id: str, need_name: int = 1) -> dict[str, Any]:
        access_token = await self.get_access_token(settings.wecom_contact_secret)
        async with httpx.AsyncClient(base_url=self.base_url, timeout=15) as client:
            response = await client.post(
                "/cgi-bin/externalcontact/groupchat/get",
                params={"access_token": access_token},
                json={"chat_id": chat_id, "need_name": need_name},
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom externalcontact/groupchat/get failed: {payload}")
        return payload

    async def get_media(self, media_id: str) -> tuple[bytes, str, str | None]:
        access_token = await self.get_access_token()
        async with httpx.AsyncClient(base_url=self.base_url, timeout=30) as client:
            response = await client.get(
                "/cgi-bin/media/get",
                params={"access_token": access_token, "media_id": media_id},
            )
            response.raise_for_status()
        content_type = response.headers.get("content-type", "application/octet-stream")
        if content_type.startswith("application/json"):
            payload = response.json()
            if payload.get("errcode") != 0:
                raise RuntimeError(f"WeCom media/get failed: {payload}")
        filename = _filename_from_disposition(response.headers.get("content-disposition"))
        return response.content, content_type, filename

    async def send_kf_text(
        self, open_kfid: str, external_userid: str, content: str
    ) -> dict[str, Any]:
        access_token = await self.get_access_token()
        body = {
            "touser": external_userid,
            "open_kfid": open_kfid,
            "msgtype": "text",
            "text": {"content": content},
        }
        async with httpx.AsyncClient(base_url=self.base_url, timeout=10) as client:
            response = await client.post(
                "/cgi-bin/kf/send_msg",
                params={"access_token": access_token},
                json=body,
            )
            response.raise_for_status()
            payload = response.json()
        if payload.get("errcode") != 0:
            raise RuntimeError(f"WeCom kf/send_msg failed: {payload}")
        return payload


def _filename_from_disposition(value: str | None) -> str | None:
    if not value:
        return None
    for part in value.split(";"):
        key, separator, raw = part.strip().partition("=")
        if separator and key.lower() in {"filename", "filename*"}:
            filename = raw.strip().strip('"')
            if filename.lower().startswith("utf-8''"):
                filename = filename[7:]
            return unquote(filename)
    return None
