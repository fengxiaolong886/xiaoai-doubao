"""Report login response structure without exposing credentials or tokens."""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit, urljoin, parse_qs

import aiohttp
from miservice import MiAccount, MiNAService
from miservice.miaccount import parse_resp


class DiagnosticAccount(MiAccount):
    async def _confirm_phone(self, response, kwargs):
        final = urlsplit(str(response.url))
        if final.hostname != 'account.xiaomi.com' or final.path != '/fe/service/verifyPhone':
            return
        candidate = parse_qs(final.query).get('confirmUrl', [''])[0]
        if not candidate:
            return
        destination = urljoin('https://account.xiaomi.com', candidate)
        target = urlsplit(destination)
        if (target.scheme != 'https' or target.netloc != 'account.xiaomi.com'
                or target.username or target.password):
            raise RuntimeError('Unexpected confirmation host; stopped.')
        if getattr(self, '_confirm_followed', False):
            raise RuntimeError('Confirmation repeated; stopped.')
        print('Xiaomi asks: Is the phone number that just received the SMS still in use?')
        answer = await asyncio.get_running_loop().run_in_executor(None, input, 'Confirm only if yes: type y or yes and press Enter (otherwise n): ')
        if answer.strip().lower() not in ('y', 'yes'):
            raise RuntimeError('Phone confirmation declined; stopped.')
        self._confirm_followed = True
        print('DIAG continuing_confirm_phone', flush=True)
        async with self.request(destination, headers=kwargs.get('headers'), cookies=kwargs.get('cookies')) as continuation:
            await continuation.read()

    def request(self, url, method='GET', **kwargs):
        @asynccontextmanager
        async def wrapped():
            async with super(DiagnosticAccount, self).request(url, method, **kwargs) as response:
                route = urlsplit(url).path
                if urlsplit(url).hostname == 'account.xiaomi.com':
                    info = {'step': route, 'http': response.status,
                            'final_path': urlsplit(str(response.url)).path,
                            'cookie_names': sorted({c.key for c in self._session.cookie_jar})}
                    raw = await response.read()
                    try:
                        data = parse_resp(raw)
                        info['fields'] = sorted(data.keys())
                        for key in ('code', 'result', 'securityStatus'):
                            if key in data and isinstance(data[key], (int, bool)):
                                info[key] = data[key]
                        if data.get('location'):
                            info['next_path'] = urlsplit(data['location']).path
                    except (ValueError, TypeError, AttributeError):
                        info['body_type'] = 'non-json'
                    print('DIAG ' + json.dumps(info, ensure_ascii=True), flush=True)
                    await self._confirm_phone(response, kwargs)
                yield response
        return wrapped()


async def run():
    if not os.environ.get('MI_USER') or not os.environ.get('MI_PASS'):
        print('Account/password missing in this window. No login attempted.')
        return
    logging.getLogger('miservice').disabled = True
    async with aiohttp.ClientSession() as session:
        account = DiagnosticAccount(session, os.environ['MI_USER'], os.environ['MI_PASS'],
                                    str(Path.home() / '.mi.token'))
        try:
            devices = await MiNAService(account).device_list()
            print('LOGIN_OK')
            for device in devices:
                print(json.dumps({key: device.get(key) for key in ('name', 'hardware')}, ensure_ascii=False))
        except Exception:
            print('LOGIN_FAILED: diagnostic above contains status and field names only.')


if __name__ == '__main__':
    asyncio.run(run())
