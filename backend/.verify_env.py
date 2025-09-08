## (To be removed): For running backend - to test required packages/libraries
import importlib.metadata as m

def ver(name):
    try:
        return m.version(name)
    except Exception:
        try:
            mod = __import__(name.replace('-','_'))
            return getattr(mod, '__version__', 'no __version__')
        except Exception as e:
            return f'err:{e}'

for pkg in ['python-dotenv','psycopg','pydantic','pydantic-core','uvicorn','fastapi','httpx']:
    print(pkg, ver(pkg))

# try importing the FastAPI app
try:
    import app.main as am
    print('APP OK', getattr(am.app, 'title', 'no title'))
except Exception as e:
    print('APP IMPORT ERROR:', type(e).__name__, e)
