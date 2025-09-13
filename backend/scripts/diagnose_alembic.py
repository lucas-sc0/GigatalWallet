import os, psycopg
from urllib.parse import urlparse

def get_conn():
    url=os.getenv('DATABASE_URL','postgresql+psycopg://admin:123@localhost:5432/gigatal_db').replace('postgresql+psycopg','postgresql')
    p=urlparse(url)
    return psycopg.connect(dbname=p.path.lstrip('/'),user=p.username,password=p.password,host=p.hostname,port=p.port)

with get_conn() as conn:
    with conn.cursor() as cur:
        # alembic_version
        try:
            cur.execute('select version_num from alembic_version')
            rows=cur.fetchall()
            print('alembic_version rows:', rows)
        except Exception as e:
            print('alembic_version table missing:', e)
        for t in ('app_user','wallet'):
            cur.execute('select to_regclass(%s)',(t,))
            print(f'table {t}:', cur.fetchone()[0])
