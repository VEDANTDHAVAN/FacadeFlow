from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

for dbname in ['postgres', 'facadeflow_test']:
    url = 'postgresql+psycopg://facadeflow:sB4w8EPKVCVj8j4R2cTH@localhost:5432/' + dbname
    try:
        e = create_engine(url, isolation_level='AUTOCOMMIT', poolclass=NullPool)
        with e.connect() as c:
            print(dbname, 'OK ->', c.execute(text('select 1')).scalar())
    except Exception as ex:
        print(dbname, 'FAIL ->', str(ex)[:150])
