import os
import base64
from dotenv import load_dotenv

from fastapi import FastAPI, Response
import uvicorn

from typing import List

app = FastAPI(title="Sota Subscription Proxy")
load_dotenv()

sub_path = os.getenv("GUARD_PATH", "")
if (sub_path == "/"):
    raise ValueError("No path was provided!")
sub_path += "/sub"

@app.get("/" + sub_path)
def get_subscription():
    """Эндпоинт для получения всех конфигов"""
    try:
        with open("all_configs.txt", mode="r", encoding="utf-8") as profiles:
            raw_profiles = profiles.read()
        
        return base64.b64encode(raw_profiles.encode("utf-8")).decode("utf-8")

    except Exception as e:
        return Response(content=f"Error: {str(e)}", status_code=500)

if __name__ == "__main__":
    print(f"[*] Server started: http://0.0.0.0:8000/{sub_path}")
    uvicorn.run(app, host="0.0.0.0", port=8000)
