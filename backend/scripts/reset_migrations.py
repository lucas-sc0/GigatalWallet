import os, psycopg
from urllib.parse import urlparse

url=os.getenv('DATABASE_URL','postgresql+psycopg://admin:123@localhost:5432/gigatal_db').replace('postgresql+psycopg','postgresql')
p=urlparse(url)
conn=psycopg.connect(dbname=p.path.lstrip('/'),user=p.username,password=p.password,host=p.hostname,port=p.port)
cur=conn.cursor()
cur.execute('DROP TABLE IF EXISTS alembic_version CASCADE;')
conn.commit()
print('Dropped alembic_version; DB ready for fresh stamp')
cur.close();conn.close()
