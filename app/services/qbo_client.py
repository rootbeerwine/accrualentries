from __future__ import annotations

from datetime import datetime, timedelta, timezone
from authlib.integrations.httpx_client import AsyncOAuth2Client
import httpx
from app.core.config import get_settings
from app.core.security import TokenCipher
from app.models import Company

settings = get_settings()


class QBOClient:
    def __init__(self, company: Company):
        self.company = company
        self.cipher = TokenCipher(settings.token_encryption_key)
        self.base = 'https://sandbox-quickbooks.api.intuit.com' if settings.intuit_environment == 'sandbox' else 'https://quickbooks.api.intuit.com'

    async def _client(self):
        token = {
            'access_token': self.cipher.decrypt(self.company.access_token_encrypted),
            'refresh_token': self.cipher.decrypt(self.company.refresh_token_encrypted),
            'token_type': 'bearer',
        }
        return AsyncOAuth2Client(
            settings.intuit_client_id,
            settings.intuit_client_secret,
            token=token,
            timeout=30,
        )

    async def _request(self, method: str, path: str, **kwargs):
        async with await self._client() as client:
            resp = await client.request(method, f'{self.base}{path}', **kwargs)
            if resp.status_code == 401:
                await self.refresh_tokens()
                return await self._request(method, path, **kwargs)
            resp.raise_for_status()
            return resp.json()

    async def refresh_tokens(self):
        refresh_token = self.cipher.decrypt(self.company.refresh_token_encrypted)
        async with AsyncOAuth2Client(settings.intuit_client_id, settings.intuit_client_secret) as client:
            token = await client.refresh_token('https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer', refresh_token=refresh_token)
        self.company.access_token_encrypted = self.cipher.encrypt(token['access_token'])
        self.company.refresh_token_encrypted = self.cipher.encrypt(token['refresh_token'])
        self.company.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=token.get('expires_in', 3600))

    async def get_bill(self, bill_id: str) -> dict:
        realm_id = self.company.realm_id
        return await self._request('GET', f'/v3/company/{realm_id}/bill/{bill_id}?minorversion=75')

    async def get_purchase(self, purchase_id: str) -> dict:
        realm_id = self.company.realm_id
        return await self._request('GET', f'/v3/company/{realm_id}/purchase/{purchase_id}?minorversion=75')

    async def create_journal_entry(self, payload: dict) -> dict:
        realm_id = self.company.realm_id
        return await self._request('POST', f'/v3/company/{realm_id}/journalentry?minorversion=75', json=payload)

    async def query_account_by_name_type(self, name: str, account_type: str = 'Other Current Asset') -> dict | None:
        realm_id = self.company.realm_id
        query = f"select * from Account where Name = '{name}' and AccountType = '{account_type}'"
        params = httpx.QueryParams({'query': query})
        data = await self._request('GET', f"/v3/company/{realm_id}/query?{params}&minorversion=75")
        accounts = data.get('QueryResponse', {}).get('Account', [])
        return accounts[0] if accounts else None

    async def create_prepaid_account(self, name: str) -> dict:
        realm_id = self.company.realm_id
        payload = {'Name': name, 'AccountType': 'Other Current Asset', 'AccountSubType': 'PrepaidExpenses'}
        # TODO: Confirm AccountSubType options per Intuit docs: https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/account
        return await self._request('POST', f'/v3/company/{realm_id}/account?minorversion=75', json=payload)

    async def get_journal_entry(self, je_id: str) -> dict:
        realm_id = self.company.realm_id
        return await self._request('GET', f'/v3/company/{realm_id}/journalentry/{je_id}?minorversion=75')
