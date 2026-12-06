import os, secrets, time, math
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel


# Load a small local .env file without adding another dependency. Environment
# variables already set by the shell always take precedence.
def load_local_env(path: Path):
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key, value = key.strip(), value.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip('"\'')


load_local_env(Path(__file__).with_name('.env'))

app = FastAPI()
sessions = {};
locations = {}


class Login(BaseModel):
    user: str


class Position(BaseModel):
    lat: float
    lng: float
    accuracy: float


def identity(request):
    token = request.headers.get('Authorization', '').removeprefix('Bearer ')
    entry = sessions.get(token)
    if not entry or entry[1] < time.time(): raise HTTPException(401)
    return entry[0], token


@app.get('/')
def index(): return FileResponse(Path(__file__).with_name('index.html'))


@app.get('/favicon.svg')
def favicon(): return FileResponse(Path(__file__).with_name('favicon.svg'), media_type='image/svg+xml')


@app.get('/manifest.json')
def manifest(): return FileResponse(Path(__file__).with_name('manifest.json'), media_type='application/manifest+json')


@app.post('/login')
def login(data: Login):
    # Password-free login is intentionally limited to this demonstration app.
    # The generated bearer token still keeps Alice's and Bob's sessions separate.
    if data.user not in ('Alice', 'Bob'): raise HTTPException(401,
                                                              'Invalid user')
    token = secrets.token_urlsafe(32);
    sessions[token] = (data.user, time.time() + 43200)
    return {'token': token}


@app.post('/position')
def position(data: Position, request: Request):
    user, token = identity(request)
    if not (-90 <= data.lat <= 90 and -180 <= data.lng <= 180 and math.isfinite(
            data.accuracy) and data.accuracy >= 0): raise HTTPException(400)
    locations[user] = {**data.model_dump(), 'time': time.time(), 'owner': token}
    return {'ok': True}


@app.get('/positions')
def positions(request: Request):
    identity(request)
    return {u: {k: v for k, v in p.items() if k != 'owner'} for u, p in
            locations.items() if time.time() - p['time'] < 30}


@app.post('/stop')
def stop(request: Request):
    user, token = identity(request)
    if locations.get(user, {}).get('owner') == token: locations.pop(user, None)
    return {'ok': True}


@app.post('/logout')
def logout(request: Request):
    stop(request);
    _, token = identity(request);
    sessions.pop(token, None);
    return {'ok': True}


if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get('HOST', '127.0.0.1'),
        port=int(os.environ.get('PORT', '8000')),
    )
