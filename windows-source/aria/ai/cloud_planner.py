"""Opt-in cloud text planner and Windows Credential Manager storage.

Only fixed official provider endpoints are supported. No key is stored in the
project, environment, logs, model prompts, or GitHub. No automatic fallback.
"""
from __future__ import annotations

import re
from typing import Any
import requests

PROVIDERS = {
    "nvidia": ("NVIDIA NIM", "https://integrate.api.nvidia.com/v1/chat/completions"),
    "openai": ("OpenAI", "https://api.openai.com/v1/chat/completions"),
}
SERVICE = "ARIA.CloudModel"
_CREDENTIAL_TEXT = re.compile(r"(?i)(?:\b(?:password|passcode|otp|api key|access token)\s*(?:is|=|:)\s*\S{3,}|\b(?:sk-|nvapi-)[A-Za-z0-9_-]{12,})")

def contains_credential_text(value: str) -> bool:
    return isinstance(value, str) and bool(_CREDENTIAL_TEXT.search(value))

def _provider(provider: str) -> str:
    if provider not in PROVIDERS:
        raise ValueError("Unsupported cloud model provider.")
    return provider

class ProviderKeyStore:
    def __init__(self, backend=None):
        self._backend = backend

    def _vault(self):
        if self._backend is not None:
            return self._backend
        try:
            from keyring.backends.Windows import WinVaultKeyring
            return WinVaultKeyring()
        except Exception:
            raise RuntimeError("Windows Credential Manager is unavailable; key not saved.") from None

    def save(self, provider: str, value: str) -> None:
        provider = _provider(provider)
        if not isinstance(value,str) or not value.strip() or len(value)>4096 or any(ch in value for ch in "\r\n"):
            raise ValueError("Enter a valid nonempty API key.")
        try:
            self._vault().set_password(SERVICE, provider, value.strip())
        except Exception:
            raise RuntimeError("Secure key storage failed; no key was displayed.") from None

    def read(self, provider: str) -> str:
        provider = _provider(provider)
        try:
            value = self._vault().get_password(SERVICE,provider)
        except Exception:
            raise RuntimeError("Secure key storage is unavailable.") from None
        if not isinstance(value,str) or not value:
            raise RuntimeError("No saved API key for the selected provider.")
        return value

    def has(self, provider: str) -> bool:
        try:
            return bool(self.read(provider))
        except (ValueError,RuntimeError):
            return False

    def remove(self, provider: str) -> None:
        provider=_provider(provider)
        try:
            self._vault().delete_password(SERVICE,provider)
        except Exception:
            raise RuntimeError("Could not remove the stored key.") from None

class CloudPlannerBrain:
    """OpenAI-compatible text-only planning; never executes model tool calls."""
    def __init__(self, provider: str, model: str, keys: ProviderKeyStore | None = None, session=None):
        self.provider=_provider(provider)
        if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}",model):
            raise ValueError("Enter the model identifier from your selected provider.")
        self.model=model
        self.base_url=PROVIDERS[self.provider][1]
        self.keys=keys or ProviderKeyStore()
        self._session=session

    def chat(self,messages:list[dict[str,Any]],tools=None,stream=False,**kwargs)->dict:
        if tools or stream:
            raise ValueError("Cloud planning supports text-only non-streaming requests.")
        if not isinstance(messages,list) or not messages or len(messages)>32:
            raise ValueError("Invalid planning messages.")
        safe=[]
        for m in messages:
            if not isinstance(m,dict) or m.get("role") not in {"system","user","assistant"} or not isinstance(m.get("content"),str):
                raise ValueError("Only text messages can be sent to the cloud planner.")
            safe.append({"role":m["role"],"content":m["content"]})
        if sum(len(m["content"]) for m in safe)>32000:
            raise ValueError("Planning input exceeds the message limit.")
        key=self.keys.read(self.provider)
        if any(key in m["content"] or (m["role"]=="user" and contains_credential_text(m["content"])) for m in safe):
            raise ValueError("An API key was detected in planner text; request blocked.")
        # Explicit endpoint, no redirects, no automatic retry that could incur duplicate charges.
        session=self._session or requests.Session()
        try:
            session.trust_env=False
            response=session.post(self.base_url,json={"model":self.model,"messages":safe,"stream":False,"max_tokens":1024},headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},timeout=(5,45),allow_redirects=False)
            if response.status_code!=200:
                raise RuntimeError("Cloud model request failed (HTTP "+str(response.status_code)+").")
            body=response.json()
            text=body["choices"][0]["message"]["content"]
            if not isinstance(text,str) or not text.strip():
                raise ValueError("No text returned.")
            return {"content":text,"tool_calls":[],"stats":{}}
        except (requests.RequestException,KeyError,IndexError,TypeError,ValueError):
            raise RuntimeError("Cloud model did not return a valid planning response.") from None
        finally:
            if self._session is None:
                session.close()
