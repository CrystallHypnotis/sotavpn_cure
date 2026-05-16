import os
import asyncio
import base64
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, HTTPException
import uvicorn

import scraper

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

conf = scraper.Config()

update_trigger = asyncio.Event()


@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(scraper.update_handler(conf, update_trigger))

    yield


app = FastAPI(
    title="sotavpn_cure",
    lifespan=lifespan
)


@app.get("/" + conf.GUARD_PATH + "/all_sub")
async def get_all_subscription():
    """Endpoint to get all profiles"""
    try:
        with open(conf.FILE_ALL, mode="r", encoding="utf-8") as profiles:
            raw_profiles = profiles.read()
        
        return Response(
            content=base64.b64encode(raw_profiles.encode("utf-8")).decode("utf-8"),
            media_type="text/plain"
        )
    except FileNotFoundError:
        logger.error(f"Profiles file not found: {conf.FILE_ALL}")
        raise HTTPException(status_code=404, detail="Profiles not available")
    except Exception as e:
        logger.error(f"Error reading profiles: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/" + conf.GUARD_PATH + "/best_sub")
async def get_best_subscription():
    """Endpoint to get best profiles"""
    try:
        with open(conf.FILE_BEST, mode="r", encoding="utf-8") as profiles:
            raw_profiles = profiles.read()
        
        return Response(
            content=base64.b64encode(raw_profiles.encode("utf-8")).decode("utf-8"),
            media_type="text/plain"
        )
    except FileNotFoundError:
        logger.error(f"Best profiles file not found: {conf.FILE_BEST}")
        raise HTTPException(status_code=404, detail="Best profiles not available")
    except Exception as e:
        logger.error(f"Error reading best profiles: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/" + conf.GUARD_PATH + "/update")
async def force_update():
    """Endpoint to force update profiles via existing handler"""
    try:
        update_trigger.set()
        
        return Response(
            content="Force update signal sent to background worker.",
            status_code=202,
            media_type="text/plain"
        )
    except Exception as e:
        logger.error(f"Error triggering update: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to trigger update")




if __name__ == "__main__":
    host = os.getenv("UVICORN_HOST", "0.0.0.0")
    port = int(os.getenv("HTTP_PORT", "8000"))
    
    uvicorn.run(app, host=host, port=port)
