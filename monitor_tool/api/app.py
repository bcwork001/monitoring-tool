from fastapi import FastAPI, Request
from monitor_tool.api.router import router as monitor_router
from monitor_tool.utils.logger import setup_logger
import time

# Use the standard project logger
logger = setup_logger()

app = FastAPI(title="Procedura Monitor Tool API")

# Middleware to log API requests for terminal visibility
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = (time.time() - start_time) * 1000
    
    # Using the standard logger - propagation to root ensures terminal output
    logger.info(f"API REQUEST: {request.method} {request.url.path} - {response.status_code} ({process_time:.2f}ms)")
    
    return response

# Include the router
app.include_router(monitor_router, prefix="/api/v1", tags=["monitor"])

@app.get("/")
def root():
    return {"message": "Welcome to Procedura Monitor Tool API", "docs": "/docs"}
