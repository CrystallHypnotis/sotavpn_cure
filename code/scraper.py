"""
SotaVPN Scraper Module

This module handles fetching VPN configurations from SotaVPN API
and converting them to VLESS subscription links.
"""

import os
import hashlib
import secrets
import logging
from dotenv import load_dotenv
from httpx import AsyncClient, Timeout, HTTPStatusError, RequestError
from urllib.parse import quote
import asyncio
from typing import Optional

logger = logging.getLogger(__name__)


class Config:
    """Configuration class for the scraper"""
    
    def __init__(self):
        load_dotenv()

        # Required configuration
        self.SOTAVPN_URL = os.getenv('SOTAVPN_URL', "").strip()
        if not self.SOTAVPN_URL:
            raise ValueError("[!] No SOTAVPN_URL was provided!")

        self.ACCESS_KEY = os.getenv('ACCESS_KEY', "").strip()
        if not self.ACCESS_KEY:
            raise ValueError("[!] No access key was provided!")

        self.GUARD_PATH = os.getenv('GUARD_PATH', "").strip()
        if not self.GUARD_PATH:
            raise ValueError("[!] No guard path provided!")

        # Optional configuration with defaults
        self.HWID = os.getenv("HWID", "").strip()
        if not self.HWID:
            logger.info("[*] HWID wasn't provided, generating random one...")
            self.HWID = self.generate_random_hwid()

        self.REQUESTS_DELAY = float(os.getenv('REQUESTS_DELAY', '1') or '1')
        self.VERBOSE = int(os.getenv('VERBOSE', '0') or '0')

        self.FILE_ALL = os.getenv('FILE_ALL', 'all_configs.txt') or 'all_configs.txt'
        self.FILE_BEST = os.getenv('FILE_BEST', 'best_configs.txt') or 'best_configs.txt'

        self.UPDATE_INTERVAL = self._parse_update_interval(
            os.getenv('UPDATE_INTERVAL', '12h') or '12h'
        )

        self.BASE_URL = f"https://{self.SOTAVPN_URL}/api/v1/public"

    @staticmethod
    def _parse_update_interval(value: str) -> int:
        """Parse update interval from string (e.g., '12h', '30m', '3600s')"""
        tmp = value.strip().lower()
        match tmp[-1]:
            case 'h':
                return int(tmp[:-1]) * 60 * 60
            case 'm':
                return int(tmp[:-1]) * 60
            case 's':
                return int(tmp[:-1])
            case _:
                try:
                    return int(tmp)
                except ValueError:
                    raise ValueError("[!] Invalid time format! Use suffixes: h (hours), m (minutes), s (seconds)")

    def generate_random_hwid(self) -> str:
        """Generate a random HWID using SHA256"""
        return hashlib.sha256(secrets.token_bytes(32)).hexdigest()


def get_vless_link(config_data: dict, server_name: str) -> Optional[str]:
    """
    Convert sing-box configuration structure to VLESS link.
    
    Args:
        config_data: Dictionary containing the VPN configuration
        server_name: Name to display in client
        
    Returns:
        VLESS link string or None if configuration is invalid
    """
    outbounds = config_data.get('outbounds', [])
    proxy = next((o for o in outbounds if o.get('tag') == 'proxy'), None)
    
    if not proxy:
        return None

    v_id = proxy.get('uuid')
    addr = proxy.get('server')
    port = proxy.get('server_port')
    flow = proxy.get('flow', 'xtls-rprx-vision')
    
    tls = proxy.get('tls', {})
    reality = tls.get('reality', {})
    pbk = reality.get('public_key', '')
    sid = reality.get('short_id', '')
    sni = tls.get('server_name', '')
    fp = tls.get('utls', {}).get('fingerprint', 'chrome')
    
    if not all([v_id, addr, port, pbk, sni]):
        logger.warning(f"Missing required fields for server {server_name}")
        return None
    
    link = (
        f"vless://{v_id}@{addr}:{port}?"
        f"encryption=none&security=reality"
        f"&sni={quote(sni, safe='')}"
        f"&fp={fp}"
        f"&pbk={pbk}"
        f"&sid={sid}"
        f"&flow={flow}"
        f"#{quote(server_name, safe='')}"
    )
    
    return link


async def update_profiles(conf: Config) -> None:
    """Background task for periodic data updates"""
    headers = {
        "user-agent": "Sota Connect (v1.7.7/windows)",
        "x-access-key": conf.ACCESS_KEY,
        "x-hwid": conf.HWID,
        "content-type": "application/json"
    }

    if conf.VERBOSE:
        logger.info(f"[*] Starting data collection. HWID: {conf.HWID}...")

    max_retries = 3
    timeout = Timeout(timeout=30.0)

    async with AsyncClient(timeout=timeout) as client:
        for attempt in range(max_retries):
            try:
                r_list = await client.get(
                    f"{conf.BASE_URL}/connection/list", 
                    headers=headers
                )
                r_list.raise_for_status()
                locations = r_list.json()
                
                all_links: list[str] = []
                best_links: list[str] = []

                for loc in locations:
                    loc_id = loc.get('id')
                    loc_name = loc.get('name', 'Unknown')
                    is_best_loc = loc.get('is_best', False)
                    gateways = loc.get('gateways', [])
                    
                    if conf.VERBOSE:
                        logger.info(f"Processing location: {loc_name}")

                    for gw in gateways:
                        gw_name = gw.get('name')
                        if conf.VERBOSE:
                            logger.info(f"  Requesting gateway: {gw_name}")

                        params = {"gate_id": loc_id, "gateway_name": gw_name}
                        gateway_ok = False

                        for gw_attempt in range(max_retries):
                            try:
                                r_conn = await client.get(
                                    f"{conf.BASE_URL}/connection/connect",
                                    headers=headers, 
                                    params=params
                                )
                                r_conn.raise_for_status()
                                vpn_cfg = r_conn.json().get('configuration', {})
                                display_name = f"Sota_{loc.get('shortname', 'VPN')}_{gw_name}"

                                link = get_vless_link(vpn_cfg, display_name)
                                if link:
                                    all_links.append(link)
                                    if is_best_loc:
                                        best_links.append(link)
                                    if conf.VERBOSE:
                                        logger.info(f"  Successfully fetched: {display_name}")

                                gateway_ok = True
                                break

                            except (HTTPStatusError, RequestError) as e:
                                if conf.VERBOSE:
                                    logger.warning(
                                        f"  Gateway attempt ({gw_attempt+1}/{max_retries}) failed: {type(e).__name__}"
                                    )
                            

                        if not gateway_ok and conf.VERBOSE:
                            logger.warning(f"  Skipping {gw_name} after {max_retries} attempts")
                        
                        await asyncio.sleep(conf.REQUESTS_DELAY)
                # Save profiles to files
                with open(conf.FILE_ALL, "w", encoding="utf-8") as f:
                    f.write("\n".join(all_links))

                with open(conf.FILE_BEST, "w", encoding="utf-8") as f:
                    f.write("\n".join(best_links))

                if conf.VERBOSE:
                    logger.info("=" * 50)
                    logger.info(f"Total collected: {len(all_links)}")
                    logger.info(f"Best servers: {len(best_links)}")
                    logger.info("=" * 50)

                return

            except Exception as e:
                logger.error(
                    f"[!] Critical error (attempt {attempt+1}/{max_retries}): {type(e).__name__} - {e}"
                )
                await asyncio.sleep(2)

        logger.error("[!] Failed to fetch location list after all attempts")


async def update_handler(conf: Config, trigger_event: asyncio.Event) -> None:
    """
    Background task handler for periodic updates.
    Runs update_profiles at specified intervals or when triggered via event.
    """
    logger.info("[*] Update handler started...")
    
    while True:
        try:
            logger.info("[*] Updating profiles...")
            await update_profiles(conf)
            
            logger.info("Entering sleep mode...")
            was_triggered = False
            
            try:
                # Ожидаем прерывания от эндпоинта или наступления таймаута
                await asyncio.wait_for(trigger_event.wait(), timeout=conf.UPDATE_INTERVAL)
                was_triggered = True
                logger.info("[*] /update endpoint triggered, forcing update...")
            except asyncio.TimeoutError:
                logger.info("[*] Update interval reached, starting scheduled update...")

            if was_triggered:
                trigger_event.clear()
            
        except Exception as e:
            logger.error(f"[!] Error occurred in update_handler: {e}", exc_info=True)
            await asyncio.sleep(10)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    conf = Config()
    mock_event = asyncio.Event()
    asyncio.run(update_handler(conf, mock_event))