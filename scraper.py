import os
import hashlib
import uuid
import requests
from urllib.parse import quote
from dotenv import load_dotenv
import secrets
import time 


load_dotenv()

# Настройки подключения
DOMAIN = os.getenv('DOMAIN', "")
if (DOMAIN == ""):
    raise ValueError("No domain was provided!")

BASE_URL = f"https://{DOMAIN}/api/v1/public"
DELAY_SECONDS = 1.2  # Задержка между запросами

# Файлы для сохранения
FILE_ALL = "all_configs.txt"
FILE_BEST = "best_configs.txt"

# Конфигурация авторизации
ACCESS_KEY = os.getenv('ACCESS_KEY', "")
if (ACCESS_KEY == ""):
    raise ValueError("No access key was provided!")

HWID = os.getenv("HWID", "")
if (HWID == ""):
    print("[*]Hwid wasn't provided, generating....")
    HWID = generate_random_hwid()

def generate_random_hwid():
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest()

def get_vless_link(config_data, server_name):
    """Преобразует структуру sing-box в VLESS ссылку"""
    outbounds = config_data.get('outbounds', [])
    proxy = next((o for o in outbounds if o.get('tag') == 'proxy'), None)
    
    if not proxy: return None
    
    # Извлекаем параметры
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

    # Сборка URI
    return (f"vless://{v_id}@{addr}:{port}?"
            f"encryption=none&security=reality&sni={sni}&"
            f"fp={fp}&pbk={pbk}&sid={sid}&flow={flow}#{quote(server_name)}")


def run():
    
    headers = {
        "user-agent": "Sota Connect (v1.7.7/windows)",
        "x-access-key": ACCESS_KEY,
        "x-hwid": HWID,
        "content-type": "application/json"
    }

    print(f"[*] Начало сбора. HWID: {HWID}...")
    
    try:
        r_list = requests.get(f"{BASE_URL}/connection/list", headers=headers, timeout=10)
        r_list.raise_for_status()
        locations = r_list.json()
        
        all_links = []
        best_links = []

        for loc in locations:
            loc_id = loc.get('id')
            loc_name = loc.get('name', 'Unknown')
            is_best_loc = loc.get('is_best', False) # Проверка флага "лучший"
            gateways = loc.get('gateways', [])
            
            print(f"\n[Локация: {loc_name}]")

            for gw in gateways:
                gw_name = gw.get('name')
                print(f"  > Запрос {gw_name}...", end=" ", flush=True)

                params = {"gate_id": loc_id, "gateway_name": gw_name}
                
                try:
                    r_conn = requests.get(f"{BASE_URL}/connection/connect", 
                                          headers=headers, params=params, timeout=10)
                    
                    if r_conn.status_code == 200:
                        cfg = r_conn.json().get('configuration', {})
                        display_name = f"Sota_{loc.get('shortname', 'VPN')}_{gw_name}"
                        link = get_vless_link(cfg, display_name)
                        
                        if link:
                            all_links.append(link)
                            if is_best_loc:
                                best_links.append(link)
                            print("OK")
                    else:
                        print(f"Error {r_conn.status_code}")
                except Exception as e:
                    print(f"Fail")

                time.sleep(DELAY_SECONDS)

        # Сохранение в файлы
        with open(FILE_ALL, "w", encoding="utf-8") as f:
            f.write("\n".join(all_links))
        
        with open(FILE_BEST, "w", encoding="utf-8") as f:
            f.write("\n".join(best_links))

        print("\n" + "="*50)
        print(f"Готово!")
        print(f"Всего собрано: {len(all_links)} (сохранено в {FILE_ALL})")
        print(f"Лучших серверов: {len(best_links)} (сохранено в {FILE_BEST})")
        print("="*50)

    except Exception as e:
        print(f"\n[X] Критическая ошибка: {e}")

if __name__ == "__main__":
    run()