from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
HANDWRITING_OCR_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/handwriting"


class BaiduOcrError(RuntimeError):
    """Raised when Baidu OCR returns an error or cannot be reached."""


class BaiduOcrClient:
    def __init__(
        self,
        api_key: str,
        secret_key: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        if not api_key or not secret_key:
            raise ValueError("Baidu OCR API key and secret key are required.")

        self.api_key = api_key
        self.secret_key = secret_key
        self.timeout = timeout
        self.max_retries = max_retries
        self._access_token: str | None = None
        self._token_expires_at = 0.0

    def recognize_handwriting(self, image_path: Path) -> dict[str, Any]:
        image_base64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload = {"image": image_base64}
        params = {"access_token": self._get_access_token()}

        return self._request_with_retries(
            "post",
            HANDWRITING_OCR_URL,
            params=params,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

    def _get_access_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._token_expires_at:
            return self._access_token

        params = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.secret_key,
        }
        response = self._request_with_retries("post", TOKEN_URL, params=params)

        token = response.get("access_token")
        expires_in = response.get("expires_in", 0)
        if not token:
            raise BaiduOcrError(f"Could not obtain Baidu access token: {response}")

        self._access_token = str(token)
        self._token_expires_at = now + max(int(expires_in) - 300, 60)
        return self._access_token

    def _request_with_retries(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response_data = self._request_json(
                    method,
                    url,
                    params=params,
                    data=data,
                    headers=headers,
                )
                if "error_code" in response_data:
                    raise BaiduOcrError(
                        "Baidu OCR error "
                        f"{response_data.get('error_code')}: {response_data.get('error_msg')}"
                    )
                return response_data
            except (HTTPError, URLError, ValueError, BaiduOcrError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    break
                time.sleep(1.5 * (attempt + 1))

        raise BaiduOcrError(f"Baidu OCR request failed: {last_error}") from last_error

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None,
        data: dict[str, Any] | None,
        headers: dict[str, str] | None,
    ) -> dict[str, Any]:
        request_url = url
        if params:
            request_url = f"{url}?{urlencode(params)}"

        encoded_data = urlencode(data or {}).encode("utf-8") if data is not None else None
        request = Request(
            request_url,
            data=encoded_data,
            headers=headers or {},
            method=method.upper(),
        )

        with urlopen(request, timeout=self.timeout) as response:
            body = response.read().decode("utf-8")

        parsed = json.loads(body)
        if not isinstance(parsed, dict):
            raise ValueError(f"Expected JSON object, got: {type(parsed).__name__}")
        return parsed
