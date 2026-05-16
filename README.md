# sotavpn_cure

A FastAPI-based proxy server that fetches VPN configurations from SotaVPN API and converts them to VLESS subscription links. The server automatically updates subscription profiles at configurable intervals and serves them via HTTP endpoints. Includes a Caddy reverse proxy for HTTPS support.


## Quick Start

### Using Docker Compose (Recommended)

1. Clone the repository:
```bash
git clone https://github.com/CrystallHypnotis/sotavpn_cure.git
cd sotavpn_cure
```

2. Copy and configure environment:
```bash
cp .env.example .env
# Edit .env with your SotaVPN credentials
```

3. Start the service:
```bash
docker compose up -d
```

4. Verify it's running:
```bash
docker logs sotavpn_cure
```

## Configuration

Copy `.env.example` to `.env` and configure the following variables:

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `ACCESS_KEY` | Your SotaVPN API access key | `your_secret_access_key_here` |
| `SOTAVPN_URL` | SotaVPN domain (without https://) | `meowconnect.com` |
| `GUARD_PATH` | Secret path to protect endpoints | `some_long_random_secret_string` |

### Optional Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `HWID` | Static hardware ID (auto-generated if not set) | - |
| `UPDATE_INTERVAL` | Update frequency (e.g., `12h`, `30m`, `3600s`) | `12h` |
| `REQUESTS_DELAY` | Delay between API requests (seconds) | `1.2` |
| `FILE_ALL` | Output file for all profiles | `all_configs.txt` |
| `FILE_BEST` | Output file for best profiles | `best_configs.txt` |
| `VERBOSE` | Enable verbose logging (0/1) | `1` |
| `UVICORN_HOST` | Host address for the server | `0.0.0.0` |
| `HTTP_PORT` | Port for the server | `8000` |
| `DOMAIN` | Domain or IP for Caddy reverse proxy | `localhost` |
| `HTTPS_PORT` | Port for HTTPS (Caddy) | `443` |

## API Endpoints

Once running, the following endpoints are available:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/{GUARD_PATH}/all_sub` | GET | Get all subscription profiles (base64 encoded) |
| `/{GUARD_PATH}/best_sub` | GET | Get best-rated subscription profiles (base64 encoded) |
| `/{GUARD_PATH}/update` | GET | Trigger manual profile update |

### Example Usage

```bash
# Get all profiles (replace GUARD_PATH with your secret and YOUR_HTTPS_PORT with your HTTPS port)
curl https://your-domain.com:YOUR_HTTPS_PORT/your_secret_path/all_sub

# Get best profiles
curl https://your-domain.com:YOUR_HTTPS_PORT/your_secret_path/best_sub

# Trigger update
curl https://your-domain.com:YOUR_HTTPS_PORT/your_secret_path/update
```

## Importing into VPN Clients

The subscription endpoints return base64-encoded VLESS links that can be directly imported into VPN clients:

### v2rayN / v2rayNG
1. Open the application
2. Go to **Subscription** → **Add subscription**
3. Enter the URL: `https://your-domain.com:YOUR_HTTPS_PORT/your_secret_path/all_sub`
4. Click **OK** and update

### Clash Verge / Clash Meta
1. Open **Profile** section
2. Click **Add Profile** → **URL**
3. Enter the subscription URL
4. Update the profile

### NekoRay / NekoBox
1. Go to **Preference** → **Subscription**
2. Click **Add**
3. Paste the subscription URL
4. Click **Update**


## Troubleshooting

### Container won't start
```bash
# Check logs
docker logs sotavpn_cure

# Verify .env configuration
docker exec sotavpn_cure env | grep -E "SOTAVPN_URL|ACCESS_KEY|GUARD_PATH"
```

### Profiles not updating
```bash
# Check if files are being created
docker exec sotavpn_cure ls -la /app/configs/

# View application logs
docker logs -f sotavpn_cure
```

### Permission issues
```bash
# Fix volume permissions
sudo chown -R $(whoami):$(whoami) ./configs
```